"""Pending action management — updates app DB only, never the mailbox."""

import math
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CurrentUser, Database, audit_log
from app.core.field_crypto import decrypt_field, encrypt_field
from app.models.enums import (
    ActionStatus,
    DeliveryStatus,
    NotificationChannel,
    NotificationType,
)
from app.schemas.actions import (
    ActionBulkRequest,
    ActionResponse,
    ActionUpdateRequest,
    EscalateRequest,
    PaginatedActions,
)
from app.services.access import resolve_access
from app.services.reminder_service import notification_channels
from app.services.suggested_reply import generate_suggested_reply

router = APIRouter(prefix="/actions", tags=["actions"])

_OPEN_STATUSES = [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]


def _to_response(doc: dict[str, Any]) -> ActionResponse:
    email_id = doc.get("email_id")
    return ActionResponse(
        id=str(doc["_id"]),
        email_id=str(email_id) if email_id is not None else "",
        conversation_id=doc.get("conversation_id"),
        action_type=doc["action_type"],
        description=doc.get("description") or "",
        sender=doc.get("sender"),
        subject=doc.get("subject"),
        priority=doc.get("priority") or 0,
        confidence=doc.get("confidence") or 0.0,
        deadline=doc.get("deadline"),
        deadline_verified=bool(doc.get("deadline_verified")),
        status=doc["status"],
        ai_explanation=doc.get("ai_explanation"),
        suggested_resolution=bool(doc.get("suggested_resolution")),
        suggested_resolution_reason=doc.get("suggested_resolution_reason"),
        snoozed_until=doc.get("snoozed_until"),
        user_notes=doc.get("user_notes"),
        completed_at=doc.get("completed_at"),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
        suggested_reply=decrypt_field(doc.get("suggested_reply")),
        escalated=bool(doc.get("escalated")),
        escalation_note=doc.get("escalation_note"),
    )


def _not_snoozed_clause(now: datetime) -> dict[str, Any]:
    return {
        "$or": [
            {"snoozed_until": None},
            {"snoozed_until": {"$exists": False}},
            {"snoozed_until": {"$lte": now}},
        ]
    }


async def _apply_action_update(
    db,
    *,
    user: dict[str, Any],
    doc: dict[str, Any],
    data: ActionUpdateRequest,
    owner_user_id: str | None = None,
) -> dict[str, Any]:
    updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
    if data.status is not None:
        if data.status not in {
            ActionStatus.PENDING,
            ActionStatus.IN_PROGRESS,
            ActionStatus.COMPLETED,
            ActionStatus.DISMISSED,
        }:
            raise HTTPException(400, detail="Invalid status transition")
        updates["status"] = data.status.value
        if data.status == ActionStatus.COMPLETED:
            updates["completed_at"] = datetime.now(UTC)
            updates["snoozed_until"] = None
        if data.status == ActionStatus.DISMISSED:
            updates["completed_at"] = None
            updates["snoozed_until"] = None
    if data.deadline is not None:
        updates["deadline"] = data.deadline
        updates["deadline_verified"] = True
    if data.clear_snooze:
        updates["snoozed_until"] = None
    elif data.snoozed_until is not None:
        updates["snoozed_until"] = data.snoozed_until
    if data.notes is not None:
        updates["user_notes"] = data.notes
    if data.suggested_resolution is not None:
        updates["suggested_resolution"] = data.suggested_resolution

    await db.actions.update_one({"_id": doc["_id"]}, {"$set": updates})

    if data.status in {ActionStatus.COMPLETED, ActionStatus.DISMISSED}:
        from app.services.reminder_service import cancel_reminders_for_action

        await cancel_reminders_for_action(db, doc["_id"])

    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="update_action",
        resource="action",
        outcome="success",
        metadata={
            "action_id": str(doc["_id"]),
            "mailbox_modified": False,
            "owner_user_id": owner_user_id or str(user["_id"]),
            "status": updates.get("status"),
        },
    )
    refreshed = await db.actions.find_one({"_id": doc["_id"]})
    return refreshed or {**doc, **updates}


@router.get("", response_model=PaginatedActions)
async def list_actions(
    user: CurrentUser,
    db: Database,
    status_filter: str | None = Query(None, alias="status"),
    action_type: str | None = None,
    exclude_action_type: str | None = None,
    min_priority: int | None = Query(None, ge=0, le=100),
    overdue: bool | None = None,
    has_deadline: bool | None = None,
    upcoming_only: bool | None = None,
    include_snoozed: bool = Query(False),
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    scope = await resolve_access(db, user)
    query: dict[str, Any] = {**scope.owner_query}
    now = datetime.now(UTC)
    and_clauses: list[dict[str, Any]] = []
    if status_filter:
        query["status"] = status_filter
    if action_type:
        query["action_type"] = action_type.upper()
    if exclude_action_type:
        query["action_type"] = {"$ne": exclude_action_type.upper()}
    if min_priority is not None:
        query["priority"] = {"$gte": min_priority}
    if overdue:
        query["deadline"] = {"$lt": now}
        query["status"] = {"$in": _OPEN_STATUSES}
    if has_deadline:
        query["deadline"] = {"$ne": None, **(query.get("deadline") or {})}
    if upcoming_only:
        query["status"] = {"$in": _OPEN_STATUSES}
        query["deadline"] = {
            "$gte": now,
            "$lte": now + timedelta(days=30),
        }
    if search:
        import re

        pattern = re.escape(search.strip())
        and_clauses.append(
            {
                "$or": [
                    {"description": {"$regex": pattern, "$options": "i"}},
                    {"subject": {"$regex": pattern, "$options": "i"}},
                    {"sender": {"$regex": pattern, "$options": "i"}},
                ]
            }
        )
    if not include_snoozed and not overdue:
        and_clauses.append(_not_snoozed_clause(now))
    if and_clauses:
        query["$and"] = and_clauses

    total = await db.actions.count_documents(query)
    skip = (page - 1) * page_size
    cursor = (
        db.actions.find(query)
        .sort([("deadline", 1), ("priority", -1)])
        .skip(skip)
        .limit(page_size)
    )
    items = [_to_response(d) async for d in cursor]
    return PaginatedActions(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.post("/bulk", response_model=dict)
async def bulk_update_actions(
    data: ActionBulkRequest,
    user: CurrentUser,
    db: Database,
):
    scope = await resolve_access(db, user)
    if data.status not in {
        ActionStatus.COMPLETED,
        ActionStatus.DISMISSED,
        ActionStatus.IN_PROGRESS,
        ActionStatus.PENDING,
    }:
        raise HTTPException(400, detail="Invalid bulk status")
    updated = 0
    for raw_id in data.ids:
        if not ObjectId.is_valid(raw_id):
            continue
        doc = await db.actions.find_one({"_id": ObjectId(raw_id), **scope.owner_query})
        if not doc:
            continue
        await _apply_action_update(
            db,
            user=user,
            doc=doc,
            data=ActionUpdateRequest(status=data.status),
            owner_user_id=str(scope.owner_id),
        )
        updated += 1
    return {"updated": updated}


@router.get("/{action_id}", response_model=ActionResponse)
async def get_action(action_id: str, user: CurrentUser, db: Database):
    if not ObjectId.is_valid(action_id):
        raise HTTPException(400, detail="Invalid action id")
    scope = await resolve_access(db, user)
    doc = await db.actions.find_one({"_id": ObjectId(action_id), **scope.owner_query})
    if not doc:
        raise HTTPException(404, detail="Action not found")
    return _to_response(doc)


@router.patch("/{action_id}", response_model=ActionResponse)
async def update_action(
    action_id: str,
    data: ActionUpdateRequest,
    user: CurrentUser,
    db: Database,
):
    """
    Mark complete / dismiss / snooze / adjust deadline.

    CRITICAL: This ONLY updates MongoDB application records.
    It NEVER modifies the original email in Gmail/Outlook.
    """
    if not ObjectId.is_valid(action_id):
        raise HTTPException(400, detail="Invalid action id")
    scope = await resolve_access(db, user)
    doc = await db.actions.find_one({"_id": ObjectId(action_id), **scope.owner_query})
    if not doc:
        raise HTTPException(404, detail="Action not found")

    refreshed = await _apply_action_update(
        db, user=user, doc=doc, data=data, owner_user_id=str(scope.owner_id)
    )
    return _to_response(refreshed)


@router.post("/{action_id}/suggested-reply")
async def action_suggested_reply(action_id: str, user: CurrentUser, db: Database):
    if not ObjectId.is_valid(action_id):
        raise HTTPException(400, detail="Invalid action id")
    scope = await resolve_access(db, user)
    doc = await db.actions.find_one({"_id": ObjectId(action_id), **scope.owner_query})
    if not doc:
        raise HTTPException(404, detail="Action not found")
    email = None
    email_id = doc.get("email_id")
    if email_id:
        oid = email_id if isinstance(email_id, ObjectId) else (
            ObjectId(email_id) if ObjectId.is_valid(str(email_id)) else None
        )
        if oid:
            email = await db.emails.find_one({"_id": oid, **scope.owner_query})
    if not email:
        raise HTTPException(404, detail="Email not found")
    text = await generate_suggested_reply(email, doc)
    await db.actions.update_one(
        {"_id": doc["_id"]},
        {"$set": {"suggested_reply": encrypt_field(text), "updated_at": datetime.now(UTC)}},
    )
    await db.emails.update_one(
        {"_id": email["_id"]},
        {"$set": {"suggested_reply": encrypt_field(text)}},
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="generate_suggested_reply",
        resource="action",
        outcome="success",
        metadata={"action_id": action_id, "mailbox_modified": False},
    )
    return {"suggested_reply": text, "copy_only": True, "mailbox_modified": False}


@router.post("/{action_id}/escalate", response_model=ActionResponse)
async def escalate_action(
    action_id: str,
    data: EscalateRequest,
    user: CurrentUser,
    db: Database,
):
    if not ObjectId.is_valid(action_id):
        raise HTTPException(400, detail="Invalid action id")
    scope = await resolve_access(db, user)
    doc = await db.actions.find_one({"_id": ObjectId(action_id), **scope.owner_query})
    if not doc:
        raise HTTPException(404, detail="Action not found")
    now = datetime.now(UTC)
    await db.actions.update_one(
        {"_id": doc["_id"]},
        {
            "$set": {
                "escalated": True,
                "escalation_note": data.note,
                "escalated_at": now,
                "escalated_by": user["_id"],
                "updated_at": now,
            }
        },
    )
    owner = await db.users.find_one({"_id": scope.owner_id})
    line = (
        f"Escalation from assistant: {doc.get('subject') or doc.get('description')}. "
        f"{data.note}"
    )
    if owner:
        for channel in notification_channels(owner):
            if channel == NotificationChannel.IN_APP.value:
                continue
            await db.notifications.insert_one(
                {
                    "user_id": owner["_id"],
                    "action_id": doc["_id"],
                    "email_id": doc.get("email_id"),
                    "notification_type": NotificationType.CRITICAL_ALERT.value,
                    "channel": channel,
                    "payload": {"text": line, "summary": line[:200], "subject": doc.get("subject")},
                    "scheduled_at": now,
                    "sent_at": None,
                    "delivery_status": DeliveryStatus.SCHEDULED.value,
                    "deduplication_key": f"escalate:{doc['_id']}:{channel}:{int(now.timestamp())}",
                    "created_at": now,
                }
            )
        await db.notifications.insert_one(
            {
                "user_id": owner["_id"],
                "action_id": doc["_id"],
                "email_id": doc.get("email_id"),
                "notification_type": NotificationType.CRITICAL_ALERT.value,
                "channel": NotificationChannel.IN_APP.value,
                "payload": {"text": line, "summary": line[:200], "subject": doc.get("subject")},
                "scheduled_at": now,
                "sent_at": now,
                "delivery_status": DeliveryStatus.SENT.value,
                "deduplication_key": f"escalate:{doc['_id']}:in_app:{int(now.timestamp())}",
                "created_at": now,
            }
        )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="escalate_action",
        resource="action",
        outcome="success",
        metadata={
            "action_id": action_id,
            "owner_user_id": str(scope.owner_id),
            "mailbox_modified": False,
        },
    )
    refreshed = await db.actions.find_one({"_id": doc["_id"]})
    return _to_response(refreshed or doc)
