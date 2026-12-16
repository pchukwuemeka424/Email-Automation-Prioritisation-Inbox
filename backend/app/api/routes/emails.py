"""Email intelligence API — read-only views of analysed emails."""

import math
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CurrentUser, Database, audit_log
from app.core.field_crypto import decrypt_email_doc, decrypt_field, encrypt_field
from app.schemas.actions import CorrectionRequest
from app.schemas.email import EmailDetail, EmailListItem, PaginatedEmails
from app.services.access import owner_preferences, resolve_access
from app.services.suggested_reply import generate_suggested_reply

router = APIRouter(prefix="/emails", tags=["emails"])


def _decrypted_list_doc(doc: dict[str, Any]) -> dict[str, Any]:
    return decrypt_email_doc(doc) or doc


def _list_item(doc: dict[str, Any]) -> EmailListItem:
    doc = _decrypted_list_doc(doc)
    return EmailListItem(
        id=str(doc["_id"]),
        account_id=str(doc["account_id"]),
        provider=doc.get("provider", ""),
        sender=doc.get("sender") or {"email": ""},
        subject=doc.get("subject") or "",
        snippet=doc.get("snippet"),
        received_at=doc["received_at"],
        classification=doc.get("classification"),
        priority_score=doc.get("priority_score"),
        requires_action=bool(doc.get("requires_action")),
        ai_summary=doc.get("ai_summary"),
        provider_thread_id=doc.get("provider_thread_id"),
        has_attachments=bool(doc.get("attachments")),
        nearest_deadline=doc.get("nearest_deadline"),
    )


@router.get("", response_model=PaginatedEmails)
async def list_emails(
    user: CurrentUser,
    db: Database,
    classification: str | None = None,
    min_priority: int | None = None,
    requires_action: bool | None = None,
    has_upcoming_deadline: bool | None = None,
    account_id: str | None = None,
    search: str | None = None,
    include_unimportant: bool = Query(
        False,
        description="When false and important_only is on, hide UNIMPORTANT/SKIPPED",
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    from app.models.enums import Classification, ProcessingStatus
    from app.services.auth_service import DEFAULT_PREFERENCES

    scope = await resolve_access(db, user)
    owner = await owner_preferences(db, scope)
    prefs = {**DEFAULT_PREFERENCES, **(owner.get("preferences") or {})}
    important_only = bool(prefs.get("important_only", True))

    query: dict[str, Any] = {**scope.owner_query}
    and_clauses: list[dict[str, Any]] = []

    if classification:
        query["classification"] = classification.upper()
    elif important_only and not include_unimportant:
        and_clauses.append(
            {
                "$or": [
                    {
                        "classification": {
                            "$in": [
                                Classification.CRITICAL.value,
                                Classification.HIGH.value,
                                Classification.MEDIUM.value,
                                Classification.LOW.value,
                            ]
                        }
                    },
                    {
                        "classification": None,
                        "processing_status": {
                            "$in": [
                                ProcessingStatus.PENDING.value,
                                ProcessingStatus.PROCESSING.value,
                            ]
                        },
                    },
                ]
            }
        )
        and_clauses.append(
            {"processing_status": {"$ne": ProcessingStatus.SKIPPED.value}}
        )

    if min_priority is not None:
        query["priority_score"] = {"$gte": min_priority}
    if requires_action is not None:
        query["requires_action"] = requires_action
    if has_upcoming_deadline:
        now = datetime.now(UTC)
        horizon = now + timedelta(days=30)
        and_clauses.append(
            {
                "$or": [
                    {"nearest_deadline": {"$gte": now, "$lte": horizon}},
                    {
                        "extracted_deadlines.resolved_at": {
                            "$gte": now.isoformat(),
                            "$lte": horizon.isoformat(),
                        }
                    },
                ]
            }
        )
    if account_id and ObjectId.is_valid(account_id):
        query["account_id"] = ObjectId(account_id)
    if and_clauses:
        query["$and"] = and_clauses

    if search:
        pattern = search.strip().lower()
        cursor = db.emails.find(query).sort("received_at", -1).limit(400)
        matched = []
        async for raw in cursor:
            doc = _decrypted_list_doc(raw)
            blob = " ".join(
                [
                    str(doc.get("subject") or ""),
                    str(doc.get("snippet") or ""),
                    str((doc.get("sender") or {}).get("email") or ""),
                    str((doc.get("sender") or {}).get("name") or ""),
                    str(doc.get("ai_summary") or ""),
                    str(doc.get("body_text") or "") if scope.can_view_body else "",
                ]
            ).lower()
            if pattern in blob:
                matched.append(doc)
        total = len(matched)
        skip = (page - 1) * page_size
        items = [_list_item(d) for d in matched[skip : skip + page_size]]
        return PaginatedEmails(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=max(1, math.ceil(total / page_size) if total else 1),
        )

    total = await db.emails.count_documents(query)
    skip = (page - 1) * page_size
    cursor = db.emails.find(query).sort("received_at", -1).skip(skip).limit(page_size)
    items = [_list_item(d) async for d in cursor]
    return PaginatedEmails(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


async def _email_detail(db, scope, email_id: str, *, audit_view: bool) -> EmailDetail:
    if not ObjectId.is_valid(email_id):
        raise HTTPException(400, detail="Invalid email id")
    doc = await db.emails.find_one({"_id": ObjectId(email_id), **scope.owner_query})
    if not doc:
        raise HTTPException(404, detail="Email not found")
    doc = _decrypted_list_doc(doc)

    actions = await db.actions.find(
        {
            **scope.owner_query,
            "email_id": {"$in": [email_id, ObjectId(email_id)]},
        }
    ).to_list(20)

    from app.services.email_parser import html_to_text, sanitize_html

    raw_html = doc.get("body_html_sanitized") or ""
    clean_html = sanitize_html(raw_html) if raw_html else None
    body_text = doc.get("body_text")
    if clean_html and (not body_text or len(body_text) < 40):
        body_text = html_to_text(clean_html) or body_text

    redacted = not scope.can_view_body
    if redacted:
        body_text = doc.get("ai_summary") or doc.get("snippet") or "Full message body is hidden for assistants."
        clean_html = None

    if audit_view and scope.is_assistant:
        await audit_log(
            db,
            user_id=str(scope.viewer_id),
            operation="view_email",
            resource="email",
            outcome="success",
            metadata={
                "email_id": email_id,
                "thread_id": doc.get("provider_thread_id"),
                "subject": doc.get("subject"),
                "owner_user_id": str(scope.owner_id),
                "body_redacted": redacted,
            },
        )

    base = _list_item(doc)
    return EmailDetail(
        **base.model_dump(),
        body_text=body_text,
        body_html_sanitized=clean_html,
        recipients=doc.get("recipients") or [],
        attachments=doc.get("attachments") or [],
        classification_explanation=doc.get("classification_explanation") or [],
        ai_confidence=doc.get("ai_confidence"),
        provider_web_link=doc.get("provider_web_link"),
        conversation_id=str(doc["conversation_id"]) if doc.get("conversation_id") else None,
        detected_actions=[
            {
                "id": str(a["_id"]),
                "action_type": a.get("action_type"),
                "description": a.get("description"),
                "status": a.get("status"),
                "deadline": a.get("deadline"),
                "priority": a.get("priority"),
                "suggested_reply": decrypt_field(a.get("suggested_reply")),
            }
            for a in actions
        ],
        extracted_deadlines=doc.get("extracted_deadlines") or [],
        body_redacted=redacted,
        suggested_reply=decrypt_field(doc.get("suggested_reply")),
        user_corrections=doc.get("user_corrections") or [],
    )


@router.get("/{email_id}", response_model=EmailDetail)
async def get_email(email_id: str, user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    return await _email_detail(db, scope, email_id, audit_view=True)


@router.post("/{email_id}/suggested-reply")
async def create_suggested_reply(email_id: str, user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    if not ObjectId.is_valid(email_id):
        raise HTTPException(400, detail="Invalid email id")
    doc = await db.emails.find_one({"_id": ObjectId(email_id), **scope.owner_query})
    if not doc:
        raise HTTPException(404, detail="Email not found")
    action = await db.actions.find_one(
        {**scope.owner_query, "email_id": {"$in": [email_id, ObjectId(email_id)]}}
    )
    text = await generate_suggested_reply(doc, action)
    await db.emails.update_one(
        {"_id": doc["_id"]},
        {"$set": {"suggested_reply": encrypt_field(text), "updated_at": datetime.now(UTC)}},
    )
    if action:
        await db.actions.update_one(
            {"_id": action["_id"]},
            {"$set": {"suggested_reply": encrypt_field(text), "updated_at": datetime.now(UTC)}},
        )
    await audit_log(
        db,
        user_id=str(scope.viewer_id),
        operation="generate_suggested_reply",
        resource="email",
        outcome="success",
        metadata={
            "email_id": email_id,
            "owner_user_id": str(scope.owner_id),
            "mailbox_modified": False,
        },
    )
    return {"suggested_reply": text, "mailbox_modified": False, "copy_only": True}


@router.post("/{email_id}/corrections")
async def add_email_correction(
    email_id: str,
    data: CorrectionRequest,
    user: CurrentUser,
    db: Database,
):
    scope = await resolve_access(db, user)
    if not ObjectId.is_valid(email_id):
        raise HTTPException(400, detail="Invalid email id")
    doc = await db.emails.find_one({"_id": ObjectId(email_id), **scope.owner_query})
    if not doc:
        raise HTTPException(404, detail="Email not found")
    sender_email = ((doc.get("sender") or {}).get("email") or "").lower()
    now = datetime.now(UTC)
    await db.corrections.insert_one(
        {
            "user_id": scope.owner_id,
            "actor_user_id": scope.viewer_id,
            "email_id": doc["_id"],
            "sender_email": sender_email,
            "kind": data.kind,
            "note": data.note,
            "created_at": now,
        }
    )
    updates: dict[str, Any] = {"updated_at": now}
    corrections = list(doc.get("user_corrections") or [])
    if data.kind not in corrections:
        corrections.append(data.kind)
    updates["user_corrections"] = corrections
    if data.kind == "not_important":
        updates["classification"] = "UNIMPORTANT"
        updates["priority_score"] = min(int(doc.get("priority_score") or 0), 20)
    if data.kind == "not_action":
        updates["requires_action"] = False
        await db.actions.update_many(
            {
                **scope.owner_query,
                "email_id": {"$in": [email_id, ObjectId(email_id)]},
                "status": {"$in": ["pending", "in_progress"]},
            },
            {"$set": {"status": "dismissed", "updated_at": now}},
        )
    if data.kind == "always_vip" and sender_email:
        owner = await db.users.find_one({"_id": scope.owner_id})
        prefs = dict((owner or {}).get("preferences") or {})
        senders = [s.lower() for s in prefs.get("important_senders") or []]
        if sender_email not in senders:
            senders.append(sender_email)
        prefs["important_senders"] = senders
        await db.users.update_one({"_id": scope.owner_id}, {"$set": {"preferences": prefs}})
        updates["priority_score"] = max(int(doc.get("priority_score") or 0), 60)
    if data.kind == "wrong_deadline":
        updates["nearest_deadline"] = None
        updates["extracted_deadlines"] = []
        await db.actions.update_many(
            {**scope.owner_query, "email_id": {"$in": [email_id, ObjectId(email_id)]}},
            {"$set": {"deadline": None, "deadline_verified": False, "updated_at": now}},
        )
    await db.emails.update_one({"_id": doc["_id"]}, {"$set": updates})
    await audit_log(
        db,
        user_id=str(scope.viewer_id),
        operation="email_correction",
        resource="email",
        outcome="success",
        metadata={
            "email_id": email_id,
            "kind": data.kind,
            "owner_user_id": str(scope.owner_id),
        },
    )
    return await _email_detail(db, scope, email_id, audit_view=False)
