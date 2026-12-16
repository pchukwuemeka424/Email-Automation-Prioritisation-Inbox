"""Reminder scheduling helpers — messaging channels only; never emails the mailbox."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.enums import (
    ActionStatus,
    DeliveryStatus,
    NotificationChannel,
    NotificationType,
)


def notification_channels(user: dict[str, Any]) -> list[str]:
    """In-app history is always recorded; messenger channels are additive."""
    channels: list[str] = [NotificationChannel.IN_APP.value]
    telegram = user.get("telegram") or {}
    whatsapp = user.get("whatsapp") or {}
    if telegram.get("linked") and telegram.get("chat_id"):
        channels.append(NotificationChannel.TELEGRAM.value)
    if whatsapp.get("linked") and whatsapp.get("phone"):
        channels.append(NotificationChannel.WHATSAPP.value)
    return channels


def _linked_channels(user: dict[str, Any]) -> list[str]:
    return notification_channels(user)


async def schedule_action_reminders(
    db: AsyncIOMotorDatabase,
    *,
    user: dict[str, Any],
    action: dict[str, Any],
    reminder_days: list[int] | None = None,
    dashboard_url: str,
) -> int:
    """Create deduplicated deadline reminder notifications for an action."""
    if not action.get("deadline"):
        return 0
    channels = notification_channels(user)

    days_list = reminder_days or [7, 3, 1, 0]
    deadline: datetime = action["deadline"]
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=UTC)

    created = 0
    now = datetime.now(UTC)
    for days in days_list:
        scheduled_at = deadline - timedelta(days=days)
        if scheduled_at < now - timedelta(hours=1):
            continue
        payload = {
            "text": (
                f"<b>Deadline reminder</b> ({days} day(s))\n\n"
                f"{action.get('description')}\n"
                f"Due: {deadline.isoformat()}\n\n"
                f'<a href="{dashboard_url}">Open dashboard</a>'
            ),
            "summary": action.get("description"),
        }
        for channel in channels:
            dedup = f"deadline:{user['_id']}:{action['_id']}:{days}d:{channel}"
            if await db.notifications.find_one({"deduplication_key": dedup}):
                continue
            await db.notifications.insert_one(
                {
                    "user_id": user["_id"],
                    "action_id": action["_id"],
                    "email_id": ObjectId(action["email_id"])
                    if ObjectId.is_valid(str(action.get("email_id", "")))
                    else None,
                    "notification_type": NotificationType.DEADLINE_REMINDER.value,
                    "channel": channel,
                    "payload": payload,
                    "scheduled_at": scheduled_at,
                    "sent_at": None,
                    "delivery_status": DeliveryStatus.SCHEDULED.value,
                    "deduplication_key": dedup,
                    "created_at": now,
                }
            )
            created += 1
    return created


async def cancel_reminders_for_action(db: AsyncIOMotorDatabase, action_id: ObjectId) -> int:
    result = await db.notifications.update_many(
        {
            "action_id": action_id,
            "delivery_status": DeliveryStatus.SCHEDULED.value,
            "notification_type": NotificationType.DEADLINE_REMINDER.value,
        },
        {"$set": {"delivery_status": DeliveryStatus.CANCELLED.value}},
    )
    return result.modified_count


async def list_overdue_actions(db: AsyncIOMotorDatabase, user_id: ObjectId) -> list[dict[str, Any]]:
    now = datetime.now(UTC)
    return await db.actions.find(
        {
            "user_id": user_id,
            "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
            "deadline": {"$lt": now},
        }
    ).sort("deadline", 1).to_list(100)
