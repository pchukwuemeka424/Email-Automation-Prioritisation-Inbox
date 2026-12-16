"""Email intelligence API — read-only views of analysed emails."""

import math
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CurrentUser, Database
from app.schemas.email import EmailDetail, EmailListItem, PaginatedEmails

router = APIRouter(prefix="/emails", tags=["emails"])


def _list_item(doc: dict[str, Any]) -> EmailListItem:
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

    prefs = {**DEFAULT_PREFERENCES, **(user.get("preferences") or {})}
    important_only = bool(prefs.get("important_only", True))

    query: dict[str, Any] = {"user_id": user["_id"]}
    and_clauses: list[dict[str, Any]] = []

    if classification:
        query["classification"] = classification.upper()
    elif important_only and not include_unimportant:
        # Show actionable classifications + still-processing mail; hide noise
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
    if search:
        and_clauses.append(
            {
                "$or": [
                    {"subject": {"$regex": search, "$options": "i"}},
                    {"snippet": {"$regex": search, "$options": "i"}},
                    {"sender.email": {"$regex": search, "$options": "i"}},
                ]
            }
        )
    if and_clauses:
        query["$and"] = and_clauses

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


@router.get("/{email_id}", response_model=EmailDetail)
async def get_email(email_id: str, user: CurrentUser, db: Database):
    if not ObjectId.is_valid(email_id):
        raise HTTPException(400, detail="Invalid email id")
    doc = await db.emails.find_one({"_id": ObjectId(email_id), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(404, detail="Email not found")

    actions = await db.actions.find(
        {
            "user_id": user["_id"],
            "email_id": {"$in": [email_id, ObjectId(email_id)]},
        }
    ).to_list(20)

    from app.services.email_parser import html_to_text, sanitize_html

    raw_html = doc.get("body_html_sanitized") or ""
    # Re-sanitize on read so older synced emails with orphan CSS render cleanly
    clean_html = sanitize_html(raw_html) if raw_html else None
    body_text = doc.get("body_text")
    if clean_html and (not body_text or len(body_text) < 40):
        body_text = html_to_text(clean_html) or body_text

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
            }
            for a in actions
        ],
        extracted_deadlines=doc.get("extracted_deadlines") or [],
    )
