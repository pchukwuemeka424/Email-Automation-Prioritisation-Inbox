"""Scheduled Celery beat tasks."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId

from app.core.config import get_settings
from app.core.database import close_db, connect_db
from app.core.logging import get_logger
from app.integrations.telegram_bot import TelegramBot
from app.models.enums import (
    ActionStatus,
    DeliveryStatus,
    NotificationChannel,
    NotificationType,
    ProcessingStatus,
)
from app.core.timeutil import briefing_due, should_defer_outbound, user_local_now
from app.services.ai_service import generate_daily_briefing
from app.services.processing_pipeline import backfill_intelligence
from app.services.reminder_service import notification_channels
from app.workers.celery_app import celery_app
from app.workers.tasks import (
    process_email_task,
    send_telegram_notification,
    send_whatsapp_notification,
    sync_email_account,
)

logger = get_logger(__name__)


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


async def _with_db(fn, *args, **kwargs):
    db = await connect_db()
    try:
        return await fn(db, *args, **kwargs)
    finally:
        await close_db()


@celery_app.task(name="app.workers.scheduled.sync_all_accounts")
def sync_all_accounts() -> dict[str, Any]:
    async def _inner(db):
        accounts = await db.email_accounts.find(
            {"sync_status": {"$ne": "disconnected"}}
        ).to_list(1000)
        queued = 0
        for acc in accounts:
            sync_email_account.delay(str(acc["_id"]))
            queued += 1
        return {"queued": queued}

    return _run(_with_db(_inner))


@celery_app.task(name="app.workers.scheduled.dispatch_notifications")
def dispatch_notifications() -> dict[str, Any]:
    async def _inner(db):
        now = datetime.now(UTC)
        pending = await db.notifications.find(
            {
                "delivery_status": DeliveryStatus.SCHEDULED.value,
                "scheduled_at": {"$lte": now},
                "channel": {
                    "$in": [
                        NotificationChannel.TELEGRAM.value,
                        NotificationChannel.WHATSAPP.value,
                        NotificationChannel.IN_APP.value,
                    ]
                },
            }
        ).limit(100).to_list(100)
        dispatched = 0
        for n in pending:
            channel = n.get("channel")
            user = await db.users.find_one({"_id": n["user_id"]})
            if (
                user
                and channel != NotificationChannel.IN_APP.value
                and should_defer_outbound(user, n.get("notification_type"), now=now)
            ):
                continue
            if channel == NotificationChannel.IN_APP.value:
                await db.notifications.update_one(
                    {"_id": n["_id"]},
                    {
                        "$set": {
                            "delivery_status": DeliveryStatus.SENT.value,
                            "sent_at": now,
                        }
                    },
                )
            elif channel == NotificationChannel.WHATSAPP.value:
                send_whatsapp_notification.delay(str(n["_id"]))
            else:
                send_telegram_notification.delay(str(n["_id"]))
            dispatched += 1
        return {"dispatched": dispatched}

    return _run(_with_db(_inner))


@celery_app.task(name="app.workers.scheduled.schedule_deadline_reminders")
def schedule_deadline_reminders() -> dict[str, Any]:
    async def _inner(db):
        now = datetime.now(UTC)
        created = 0
        users = await db.users.find({"is_active": {"$ne": False}}).to_list(1000)
        for user in users:
            membership = await db.workspace_members.find_one(
                {"user_id": user["_id"], "status": "active", "role": "assistant"}
            )
            if membership:
                continue
            channels = notification_channels(user)
            prefs = (user.get("preferences") or {}).get("notifications") or {}
            days_list = prefs.get("deadline_reminders") or [7, 3, 1, 0]
            for days in days_list:
                window_start = now + timedelta(days=days)
                window_end = window_start + timedelta(hours=6)
                actions = await db.actions.find(
                    {
                        "user_id": user["_id"],
                        "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
                        "deadline": {"$gte": window_start, "$lt": window_end},
                        "$or": [
                            {"snoozed_until": None},
                            {"snoozed_until": {"$lte": now}},
                        ],
                    }
                ).to_list(100)
                for action in actions:
                    settings = get_settings()
                    payload = {
                        "text": (
                            f"<b>Deadline reminder</b> ({days} day(s))\n\n"
                            f"{action.get('description')}\n"
                            f"Due: {action.get('deadline')}\n\n"
                            f'<a href="{settings.frontend_url}/dashboard/actions">'
                            f"Open actions</a>"
                        ),
                        "summary": action.get("description"),
                    }
                    for channel in channels:
                        dedup = f"deadline:{user['_id']}:{action['_id']}:{days}d:{channel}"
                        exists = await db.notifications.find_one({"deduplication_key": dedup})
                        if exists:
                            continue
                        await db.notifications.insert_one(
                            {
                                "user_id": user["_id"],
                                "action_id": action["_id"],
                                "email_id": ObjectId(action["email_id"])
                                if ObjectId.is_valid(str(action.get("email_id")))
                                else None,
                                "notification_type": NotificationType.DEADLINE_REMINDER.value,
                                "channel": channel,
                                "payload": payload,
                                "scheduled_at": now,
                                "sent_at": None,
                                "delivery_status": DeliveryStatus.SCHEDULED.value,
                                "deduplication_key": dedup,
                                "created_at": now,
                            }
                        )
                        created += 1
        return {"created": created}

    return _run(_with_db(_inner))


@celery_app.task(name="app.workers.scheduled.send_daily_briefings")
def send_daily_briefings() -> dict[str, Any]:
    async def _inner(db):
        now = datetime.now(UTC)
        sent = 0
        users = await db.users.find({"is_active": {"$ne": False}}).to_list(1000)
        for user in users:
            membership = await db.workspace_members.find_one(
                {"user_id": user["_id"], "status": "active", "role": "assistant"}
            )
            if membership:
                continue
            channels = notification_channels(user)
            prefs = (user.get("preferences") or {}).get("notifications") or {}
            if not prefs.get("daily_briefing_enabled", True):
                continue
            if not briefing_due(user, now=now):
                continue

            local_now = user_local_now(user, now=now)
            day_key = local_now.strftime("%Y-%m-%d")
            # Skip if already scheduled for all channels today
            if all(
                await db.notifications.find_one(
                    {"deduplication_key": f"briefing:{user['_id']}:{day_key}:{ch}"}
                )
                for ch in channels
            ):
                continue

            since = now - timedelta(hours=24)
            critical = await db.emails.count_documents(
                {"user_id": user["_id"], "classification": "CRITICAL", "received_at": {"$gte": since}}
            )
            high = await db.emails.count_documents(
                {"user_id": user["_id"], "classification": "HIGH", "received_at": {"$gte": since}}
            )
            medium = await db.emails.count_documents(
                {"user_id": user["_id"], "classification": "MEDIUM", "received_at": {"$gte": since}}
            )
            low = await db.emails.count_documents(
                {"user_id": user["_id"], "classification": "LOW", "received_at": {"$gte": since}}
            )
            unimportant = await db.emails.count_documents(
                {"user_id": user["_id"], "classification": "UNIMPORTANT", "received_at": {"$gte": since}}
            )
            total = await db.emails.count_documents(
                {"user_id": user["_id"], "received_at": {"$gte": since}}
            )
            pending = await db.actions.count_documents(
                {
                    "user_id": user["_id"],
                    "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
                }
            )
            upcoming = await db.actions.count_documents(
                {
                    "user_id": user["_id"],
                    "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
                    "deadline": {"$gte": now, "$lte": now + timedelta(days=7)},
                }
            )
            overdue = await db.actions.count_documents(
                {
                    "user_id": user["_id"],
                    "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
                    "deadline": {"$lt": now},
                }
            )
            highlights = []
            top_actions = await db.actions.find(
                {
                    "user_id": user["_id"],
                    "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
                }
            ).sort([("deadline", 1), ("priority", -1)]).limit(5).to_list(5)
            for action in top_actions:
                due = action.get("deadline")
                label = action.get("description") or action.get("subject") or "Action"
                highlights.append(f"{label}" + (f" — due {due}" if due else ""))
            if not highlights:
                top = await db.emails.find(
                    {
                        "user_id": user["_id"],
                        "classification": {"$in": ["CRITICAL", "HIGH"]},
                        "received_at": {"$gte": since},
                    }
                ).sort("priority_score", -1).limit(5).to_list(5)
                for e in top:
                    highlights.append(e.get("subject") or "Email")

            text = await generate_daily_briefing(
                {
                    "total_emails_monitored": total,
                    "critical_emails": critical,
                    "high_priority_emails": high,
                    "medium_emails": medium,
                    "low_emails": low,
                    "unimportant_emails": unimportant,
                    "pending_actions": pending,
                    "upcoming_deadlines": upcoming,
                    "overdue_actions": overdue,
                },
                highlights,
            )
            for channel in channels:
                dedup = f"briefing:{user['_id']}:{day_key}:{channel}"
                if await db.notifications.find_one({"deduplication_key": dedup}):
                    continue
                await db.notifications.insert_one(
                    {
                        "user_id": user["_id"],
                        "action_id": None,
                        "notification_type": NotificationType.DAILY_BRIEFING.value,
                        "channel": channel,
                        "payload": {"text": f"<pre>{text}</pre>", "summary": text[:200]},
                        "scheduled_at": now,
                        "sent_at": None,
                        "delivery_status": DeliveryStatus.SCHEDULED.value,
                        "deduplication_key": dedup,
                        "created_at": now,
                    }
                )
                sent += 1
        return {"scheduled": sent}

    return _run(_with_db(_inner))


@celery_app.task(name="app.workers.scheduled.renew_provider_watches")
def renew_provider_watches() -> dict[str, Any]:
    """Renew Gmail watch / Graph subscriptions when configured."""
    settings = get_settings()
    if not settings.gmail_watch_enabled and not settings.gmail_pubsub_topic:
        return {"renewed": 0, "note": "watch not configured — polling active"}
    # Full renewal requires Pub/Sub topic; polling remains the reliable fallback.
    return {"renewed": 0, "note": "configure GMAIL_PUBSUB_TOPIC for push; polling is primary"}


@celery_app.task(name="app.workers.scheduled.backfill_intelligence_task")
def backfill_intelligence_task() -> dict[str, Any]:
    async def _inner(db):
        return await backfill_intelligence(db, limit=40)

    return _run(_with_db(_inner))


@celery_app.task(name="app.workers.scheduled.reprocess_stuck_emails")
def reprocess_stuck_emails() -> dict[str, Any]:
    """Re-queue emails stuck in pending/failed processing (never SKIPPED)."""
    async def _inner(db):
        stuck = await db.emails.find(
            {
                "processing_status": {
                    "$in": [
                        ProcessingStatus.PENDING.value,
                        ProcessingStatus.FAILED.value,
                    ]
                },
                # Never re-queue promotional/noise that was intentionally skipped
                "classification": {"$ne": "UNIMPORTANT"},
            },
            {"_id": 1},
        ).sort("created_at", 1).limit(50).to_list(50)
        for doc in stuck:
            process_email_task.delay(str(doc["_id"]))
        return {"queued": len(stuck)}

    return _run(_with_db(_inner))


@celery_app.task(name="app.workers.scheduled.poll_telegram_updates")
def poll_telegram_updates() -> dict[str, Any]:
    """Poll getUpdates for user-configured bots (and optional env bot)."""
    settings = get_settings()
    if not settings.telegram_use_polling:
        return {"skipped": True}

    async def _inner(db):
        import hashlib

        from app.api.routes.telegram import process_telegram_update
        from app.integrations.telegram_bot import resolve_user_bot_credentials

        tokens: dict[str, str | None] = {}

        users = await db.users.find(
            {"telegram.bot_token_encrypted": {"$exists": True, "$nin": [None, ""]}}
        ).to_list(200)
        for user in users:
            token, _ = resolve_user_bot_credentials(user)
            if token:
                tokens[token] = None

        if settings.telegram_bot_token:
            tokens[settings.telegram_bot_token] = None

        if not tokens:
            return {"skipped": True, "reason": "no_bots"}

        total_processed = 0
        for token in tokens:
            key = hashlib.sha256(token.encode()).hexdigest()[:24]
            meta_id = f"telegram_poll_{key}"
            meta = await db.app_meta.find_one({"_id": meta_id})
            offset = int((meta or {}).get("offset") or 0)
            bot = TelegramBot(token=token)

            if not (meta or {}).get("webhook_cleared"):
                await bot.delete_webhook(drop_pending_updates=False)
                await db.app_meta.update_one(
                    {"_id": meta_id},
                    {
                        "$set": {
                            "webhook_cleared": True,
                            "updated_at": datetime.now(UTC),
                        }
                    },
                    upsert=True,
                )

            data = await bot.get_updates(offset=offset or None, timeout=0, limit=50)
            if not data.get("ok"):
                logger.warning("telegram_poll_failed", error=data)
                continue

            updates = data.get("result") or []
            next_offset = offset
            for update in updates:
                update_id = int(update.get("update_id") or 0)
                next_offset = max(next_offset, update_id + 1)
                await process_telegram_update(db, update, bot_token=token)
                total_processed += 1

            if next_offset != offset or updates:
                await db.app_meta.update_one(
                    {"_id": meta_id},
                    {
                        "$set": {
                            "offset": next_offset,
                            "updated_at": datetime.now(UTC),
                        }
                    },
                    upsert=True,
                )

        return {"ok": True, "processed": total_processed, "bots": len(tokens)}

    return _run(_with_db(_inner))


@celery_app.task(name="app.workers.scheduled.enforce_data_retention")
def enforce_data_retention() -> dict[str, Any]:
    """Redact aged email bodies. Never delete pending actions."""

    async def _inner(db):
        from app.core.field_crypto import encrypt_field
        from app.models.enums import ActionStatus
        from app.services.auth_service import DEFAULT_PREFERENCES

        redacted = 0
        users = await db.users.find({"is_active": {"$ne": False}}).to_list(2000)
        now = datetime.now(UTC)
        for user in users:
            prefs = {**DEFAULT_PREFERENCES, **(user.get("preferences") or {})}
            days = int(prefs.get("data_retention_days") or 365)
            cutoff = now - timedelta(days=days)
            open_email_ids = set()
            async for action in db.actions.find(
                {
                    "user_id": user["_id"],
                    "status": {
                        "$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]
                    },
                },
                {"email_id": 1},
            ):
                if action.get("email_id"):
                    open_email_ids.add(str(action["email_id"]))
            async for email in db.emails.find(
                {"user_id": user["_id"], "received_at": {"$lt": cutoff}},
                {"_id": 1},
            ):
                if str(email["_id"]) in open_email_ids:
                    continue
                await db.emails.update_one(
                    {"_id": email["_id"]},
                    {
                        "$set": {
                            "body_text": encrypt_field("[redacted after retention window]"),
                            "body_html_sanitized": None,
                            "snippet": encrypt_field("[redacted]"),
                            "ai_summary": encrypt_field("[redacted after retention window]"),
                            "retention_redacted": True,
                            "updated_at": now,
                        }
                    },
                )
                redacted += 1
        return {"redacted": redacted}

    return _run(_with_db(_inner))
