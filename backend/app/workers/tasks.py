"""Celery task definitions — async wrappers around sync/AI/notifications."""

from __future__ import annotations

import asyncio
from typing import Any

from bson import ObjectId

from app.core.database import close_db, connect_db
from app.core.logging import get_logger
from app.integrations.telegram_bot import (
    TelegramBot,
    action_keyboard,
    format_critical_alert,
    format_high_alert,
    resolve_user_bot_credentials,
)
from app.integrations.whatsapp_client import (
    WhatsAppClient,
    format_whatsapp_critical,
    format_whatsapp_high,
    resolve_user_whatsapp_credentials,
    strip_html,
)
from app.models.enums import DeliveryStatus, NotificationType
from app.services.processing_pipeline import process_email
from app.services.sync_service import sync_account
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


def _run(coro: Any) -> Any:
    return asyncio.run(coro)


async def _with_db(fn, *args, **kwargs):
    db = await connect_db()
    try:
        return await fn(db, *args, **kwargs)
    finally:
        await close_db()


@celery_app.task(name="app.workers.tasks.sync_email_account", bind=True, max_retries=5)
def sync_email_account(self, account_id: str) -> dict[str, Any]:
    try:
        result = _run(_with_db(sync_account, account_id))
        for eid in result.get("email_ids") or []:
            process_email_task.delay(eid)
        return result
    except Exception as exc:
        from app.integrations.gmail_client import GmailRateLimitError

        logger.exception("sync_task_failed", account_id=account_id)
        # Rate limits need a full minute+ cooldown; don't hammer Gmail.
        if isinstance(exc, GmailRateLimitError):
            raise self.retry(exc=exc, countdown=90)
        raise self.retry(exc=exc, countdown=min(2**self.request.retries * 30, 600))


@celery_app.task(name="app.workers.tasks.process_email_task", bind=True, max_retries=3)
def process_email_task(self, email_id: str) -> dict[str, Any]:
    async def _inner(db):
        email = await db.emails.find_one({"_id": ObjectId(email_id)})
        if not email:
            return {"error": "not_found"}
        user = await db.users.find_one({"_id": email["user_id"]})
        if not user:
            return {"error": "user_not_found"}
        return await process_email(db, email, user)

    try:
        return _run(_with_db(_inner))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


@celery_app.task(name="app.workers.tasks.send_telegram_notification", bind=True, max_retries=3)
def send_telegram_notification(self, notification_id: str) -> dict[str, Any]:
    async def _inner(db):
        notif = await db.notifications.find_one({"_id": ObjectId(notification_id)})
        if not notif or notif.get("delivery_status") == DeliveryStatus.SENT.value:
            return {"skipped": True}
        user = await db.users.find_one({"_id": notif["user_id"]})
        telegram = (user or {}).get("telegram") or {}
        chat_id = telegram.get("chat_id")
        if not chat_id:
            await db.notifications.update_one(
                {"_id": notif["_id"]},
                {"$set": {"delivery_status": DeliveryStatus.SKIPPED.value}},
            )
            return {"skipped": True, "reason": "no_chat"}

        payload = notif.get("payload") or {}
        ntype = notif.get("notification_type")
        if ntype == NotificationType.CRITICAL_ALERT.value:
            text = format_critical_alert(
                sender=payload.get("sender", ""),
                subject=payload.get("subject", ""),
                summary=payload.get("summary", ""),
                action=payload.get("action"),
                deadline=payload.get("deadline"),
                priority=payload.get("priority", 0),
                dashboard_url=payload.get("dashboard_url", ""),
            )
        elif ntype == NotificationType.HIGH_ALERT.value:
            text = format_high_alert(
                sender=payload.get("sender", ""),
                subject=payload.get("subject", ""),
                summary=payload.get("summary", ""),
                priority=payload.get("priority", 0),
                dashboard_url=payload.get("dashboard_url", ""),
            )
        else:
            text = payload.get("text") or payload.get("summary") or "INBOX SENTINEL AI notification"

        token, username = resolve_user_bot_credentials(user)
        if not token:
            await db.notifications.update_one(
                {"_id": notif["_id"]},
                {"$set": {"delivery_status": DeliveryStatus.SKIPPED.value}},
            )
            return {"skipped": True, "reason": "no_bot_token"}

        bot = TelegramBot(token=token, username=username)
        markup = None
        action_id = notif.get("action_id")
        if action_id:
            markup = action_keyboard(str(action_id))
        result = await bot.send_message(chat_id, text, reply_markup=markup)
        from datetime import UTC, datetime

        if result.get("ok"):
            await db.notifications.update_one(
                {"_id": notif["_id"]},
                {
                    "$set": {
                        "delivery_status": DeliveryStatus.SENT.value,
                        "sent_at": datetime.now(UTC),
                    }
                },
            )
            return {"sent": True}
        await db.notifications.update_one(
            {"_id": notif["_id"]},
            {"$set": {"delivery_status": DeliveryStatus.FAILED.value, "error": str(result)}},
        )
        return {"sent": False, "error": result}

    try:
        return _run(_with_db(_inner))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30)


@celery_app.task(name="app.workers.tasks.send_whatsapp_notification", bind=True, max_retries=3)
def send_whatsapp_notification(self, notification_id: str) -> dict[str, Any]:
    async def _inner(db):
        notif = await db.notifications.find_one({"_id": ObjectId(notification_id)})
        if not notif or notif.get("delivery_status") == DeliveryStatus.SENT.value:
            return {"skipped": True}
        user = await db.users.find_one({"_id": notif["user_id"]})
        whatsapp = (user or {}).get("whatsapp") or {}
        phone = whatsapp.get("phone")
        if not phone or not whatsapp.get("linked"):
            await db.notifications.update_one(
                {"_id": notif["_id"]},
                {"$set": {"delivery_status": DeliveryStatus.SKIPPED.value}},
            )
            return {"skipped": True, "reason": "no_phone"}

        token, phone_number_id = resolve_user_whatsapp_credentials(user)
        if not token or not phone_number_id:
            await db.notifications.update_one(
                {"_id": notif["_id"]},
                {"$set": {"delivery_status": DeliveryStatus.SKIPPED.value}},
            )
            return {"skipped": True, "reason": "no_whatsapp_credentials"}

        payload = notif.get("payload") or {}
        ntype = notif.get("notification_type")
        if ntype == NotificationType.CRITICAL_ALERT.value:
            text = format_whatsapp_critical(
                sender=payload.get("sender", ""),
                subject=payload.get("subject", ""),
                summary=payload.get("summary", ""),
                action=payload.get("action"),
                deadline=payload.get("deadline"),
                priority=payload.get("priority", 0),
                dashboard_url=payload.get("dashboard_url", ""),
            )
        elif ntype == NotificationType.HIGH_ALERT.value:
            text = format_whatsapp_high(
                sender=payload.get("sender", ""),
                subject=payload.get("subject", ""),
                summary=payload.get("summary", ""),
                priority=payload.get("priority", 0),
                dashboard_url=payload.get("dashboard_url", ""),
            )
        else:
            raw = payload.get("text") or payload.get("summary") or "INBOX SENTINEL AI notification"
            text = strip_html(str(raw))

        client = WhatsAppClient(access_token=token, phone_number_id=phone_number_id)
        result = await client.send_text(phone, text)
        from datetime import UTC, datetime

        if result.get("ok"):
            await db.notifications.update_one(
                {"_id": notif["_id"]},
                {
                    "$set": {
                        "delivery_status": DeliveryStatus.SENT.value,
                        "sent_at": datetime.now(UTC),
                    }
                },
            )
            return {"sent": True}
        await db.notifications.update_one(
            {"_id": notif["_id"]},
            {"$set": {"delivery_status": DeliveryStatus.FAILED.value, "error": str(result)}},
        )
        return {"sent": False, "error": result}

    try:
        return _run(_with_db(_inner))
    except Exception as exc:
        raise self.retry(exc=exc, countdown=30)
