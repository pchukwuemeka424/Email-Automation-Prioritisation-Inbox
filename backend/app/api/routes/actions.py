"""Pending action management — updates app DB only, never the mailbox."""

import math
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query

from app.api.deps import CurrentUser, Database, audit_log
from app.models.enums import ActionStatus
from app.schemas.actions import ActionResponse, ActionUpdateRequest, PaginatedActions

router = APIRouter(prefix="/actions", tags=["actions"])


def _to_response(doc: dict[str, Any]) -> ActionResponse:
    return ActionResponse(
        id=str(doc["_id"]),
        email_id=str(doc.get("email_id")),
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
        completed_at=doc.get("completed_at"),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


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
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
):
    query: dict[str, Any] = {"user_id": user["_id"]}
    now = datetime.now(UTC)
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
        query["status"] = {
            "$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]
        }
    if has_deadline:
        query["deadline"] = {"$ne": None, **(query.get("deadline") or {})}
    if upcoming_only:
        # Pending/in-progress with a future (or soon) deadline within 30 days
        query["status"] = {
            "$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]
        }
        query["deadline"] = {
            "$gte": now,
            "$lte": now + timedelta(days=30),
        }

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


@router.get("/{action_id}", response_model=ActionResponse)
async def get_action(action_id: str, user: CurrentUser, db: Database):
    if not ObjectId.is_valid(action_id):
        raise HTTPException(400, detail="Invalid action id")
    doc = await db.actions.find_one({"_id": ObjectId(action_id), "user_id": user["_id"]})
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
    doc = await db.actions.find_one({"_id": ObjectId(action_id), "user_id": user["_id"]})
    if not doc:
        raise HTTPException(404, detail="Action not found")

    updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
    if data.status is not None:
        # Only user can complete/dismiss — never automatic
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
        if data.status == ActionStatus.DISMISSED:
            updates["completed_at"] = None
    if data.deadline is not None:
        updates["deadline"] = data.deadline
        updates["deadline_verified"] = True
    if data.snoozed_until is not None:
        updates["snoozed_until"] = data.snoozed_until
    if data.notes is not None:
        updates["user_notes"] = data.notes

    await db.actions.update_one({"_id": doc["_id"]}, {"$set": updates})

    # Cancel pending reminders when user completes/dismisses — mailbox untouched
    if data.status in {ActionStatus.COMPLETED, ActionStatus.DISMISSED}:
        from app.services.reminder_service import cancel_reminders_for_action

        await cancel_reminders_for_action(db, doc["_id"])

    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="action_update",
        resource="action",
        outcome="success",
        metadata={
            "action_id": action_id,
            "status": updates.get("status"),
            "mailbox_modified": False,
        },
    )
    updated = await db.actions.find_one({"_id": doc["_id"]})
    return _to_response(updated)  # type: ignore[arg-type]
