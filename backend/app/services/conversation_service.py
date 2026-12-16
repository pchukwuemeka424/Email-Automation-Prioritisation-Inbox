"""Conversation-level intelligence and memory."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.enums import ActionStatus, ConversationStatus


async def get_or_create_conversation(
    db: AsyncIOMotorDatabase,
    *,
    user_id: str,
    account_id: str,
    provider_thread_id: str,
    participants: list[str],
    email_id: str,
    received_at: datetime,
) -> dict[str, Any]:
    existing = await db.conversations.find_one(
        {
            "account_id": ObjectId(account_id),
            "provider_thread_id": provider_thread_id,
        }
    )
    now = datetime.now(UTC)
    if existing:
        await db.conversations.update_one(
            {"_id": existing["_id"]},
            {
                "$addToSet": {
                    "email_ids": email_id,
                    "participants": {"$each": participants},
                },
                "$set": {
                    "latest_activity": received_at,
                    "updated_at": now,
                },
            },
        )
        existing = await db.conversations.find_one({"_id": existing["_id"]})
        return existing  # type: ignore[return-value]

    doc = {
        "user_id": ObjectId(user_id),
        "account_id": ObjectId(account_id),
        "provider_thread_id": provider_thread_id,
        "email_ids": [email_id],
        "participants": list(set(participants)),
        "summary": None,
        "original_request": None,
        "latest_development": None,
        "outstanding_actions": [],
        "deadline": None,
        "latest_activity": received_at,
        "priority": 0,
        "status": ConversationStatus.OPEN.value,
        "created_at": now,
        "updated_at": now,
    }
    result = await db.conversations.insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc


async def update_conversation_intelligence(
    db: AsyncIOMotorDatabase,
    conversation_id: ObjectId,
    *,
    summary: str | None,
    latest_development: str | None,
    original_request: str | None,
    priority: int,
    deadline: datetime | None,
    outstanding_action_ids: list[str],
    status: ConversationStatus | None = None,
) -> None:
    updates: dict[str, Any] = {
        "updated_at": datetime.now(UTC),
        "priority": priority,
        "outstanding_actions": outstanding_action_ids,
    }
    if summary:
        from app.core.field_crypto import encrypt_field

        updates["summary"] = encrypt_field(summary)
    if latest_development:
        updates["latest_development"] = latest_development
    if original_request:
        # Only set original request if not already set
        conv = await db.conversations.find_one({"_id": conversation_id})
        if conv and not conv.get("original_request"):
            updates["original_request"] = original_request
    if deadline:
        updates["deadline"] = deadline
    if status:
        updates["status"] = status.value

    await db.conversations.update_one({"_id": conversation_id}, {"$set": updates})


async def get_conversation_context(
    db: AsyncIOMotorDatabase,
    *,
    user_id: str,
    account_id: str,
    provider_thread_id: str,
    limit: int = 5,
) -> str:
    """Build context string from prior emails in the thread."""
    emails = (
        await db.emails.find(
            {
                "user_id": ObjectId(user_id),
                "account_id": ObjectId(account_id),
                "provider_thread_id": provider_thread_id,
            }
        )
        .sort("received_at", -1)
        .limit(limit)
        .to_list(limit)
    )
    if not emails:
        return ""
    parts = []
    for e in reversed(emails):
        sender = (e.get("sender") or {}).get("email", "")
        from app.core.field_crypto import decrypt_email_doc

        decrypted = decrypt_email_doc(e) or e
        parts.append(
            f"[{decrypted.get('received_at')}] From {sender}: {decrypted.get('subject')}\n"
            f"{(decrypted.get('ai_summary') or decrypted.get('snippet') or '')[:300]}"
        )
    # Pending actions in thread
    conv = await db.conversations.find_one(
        {"account_id": ObjectId(account_id), "provider_thread_id": provider_thread_id}
    )
    if conv:
        actions = await db.actions.find(
            {
                "conversation_id": str(conv["_id"]),
                "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
            }
        ).to_list(10)
        if actions:
            parts.append("Outstanding actions:")
            for a in actions:
                parts.append(f"- {a.get('action_type')}: {a.get('description')}")
    return "\n---\n".join(parts)


async def count_thread_reminders(
    db: AsyncIOMotorDatabase,
    conversation_id: str,
) -> int:
    """Count follow-up / reminder style messages for escalation detection."""
    return await db.actions.count_documents(
        {
            "conversation_id": conversation_id,
            "action_type": {"$in": ["FOLLOW_UP_REQUIRED", "DEADLINE_APPROACHING"]},
        }
    )
