"""
Email AI processing pipeline (Steps 1–14).

Read-only: never mutates the source mailbox.
Action completion only updates MongoDB application records.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.enums import (
    ActionStatus,
    Classification,
    NotificationChannel,
    NotificationType,
    ProcessingStatus,
)
from app.services.action_detection import merge_action_from_ai
from app.services.ai_service import AIService
from app.services.conversation_service import (
    get_conversation_context,
    get_or_create_conversation,
    update_conversation_intelligence,
)
from app.services.deadline_extraction import best_deadline, extract_deadlines
from app.services.priority_scoring import (
    apply_marketing_heuristics,
    calculate_priority,
    is_promotional_noise,
)

logger = get_logger(__name__)


async def process_email(
    db: AsyncIOMotorDatabase,
    email_doc: dict[str, Any],
    user: dict[str, Any],
) -> dict[str, Any]:
    """Full pipeline for a single stored email document."""
    email_id = email_doc["_id"]
    user_id = str(user["_id"])
    prefs = user.get("preferences") or {}
    settings = get_settings()
    important_only = prefs.get("important_only", True)
    min_important = int(
        (prefs.get("priority_thresholds") or {}).get("high")
        or settings.important_min_priority
    )

    await db.emails.update_one(
        {"_id": email_id},
        {"$set": {"processing_status": ProcessingStatus.PROCESSING.value}},
    )

    try:
        sender = email_doc.get("sender") or {}
        sender_email = (sender.get("email") or "").lower()
        subject = email_doc.get("subject") or ""
        body = email_doc.get("body_text") or ""
        ignored = [s.lower() for s in prefs.get("ignored_senders") or []]
        important = [s.lower() for s in prefs.get("important_senders") or []]
        trusted = [s.lower() for s in prefs.get("trusted_organisations") or []]

        is_ignored = sender_email in ignored or any(
            sender_email.endswith("@" + d.lstrip("@")) for d in ignored if "@" not in d or d.startswith("@")
        )
        is_important = sender_email in important
        is_trusted = any(t in sender_email for t in trusted)

        # Cheap pre-filter: skip spam/promo/newsletter before LLM
        heuristics = apply_marketing_heuristics(
            subject, body, email_doc.get("headers") or {}
        )
        skip_noise = settings.skip_promotions and important_only and is_promotional_noise(
            heuristics=heuristics,
            label_ids=email_doc.get("label_ids") or [],
            categories=email_doc.get("gmail_categories") or [],
        )
        if skip_noise or is_ignored:
            await db.emails.update_one(
                {"_id": email_id},
                {
                    "$set": {
                        "classification": Classification.UNIMPORTANT.value,
                        "priority_score": 0,
                        "ai_summary": "Skipped — promotional, newsletter, or ignored sender.",
                        "classification_explanation": [
                            "Excluded by important-only pre-filter (no AI run)."
                        ],
                        "ai_confidence": 1.0,
                        "requires_action": False,
                        "extracted_deadlines": [],
                        "processing_status": ProcessingStatus.SKIPPED.value,
                        "processed_at": datetime.now(UTC),
                        "is_marketing": heuristics.get("is_marketing", False),
                        "is_newsletter": heuristics.get("is_newsletter", False),
                    }
                },
            )
            logger.info(
                "email_skipped_noise",
                email_id=str(email_id),
                ignored=is_ignored,
                marketing=heuristics.get("is_marketing"),
                newsletter=heuristics.get("is_newsletter"),
            )
            return {
                "email_id": str(email_id),
                "classification": Classification.UNIMPORTANT.value,
                "priority_score": 0,
                "skipped": True,
            }

        # Conversation context
        account_id = str(email_doc["account_id"])
        thread_id = email_doc.get("provider_thread_id") or email_doc["provider_message_id"]
        context = await get_conversation_context(
            db,
            user_id=user_id,
            account_id=account_id,
            provider_thread_id=thread_id,
        )

        # Participants
        participants = [sender_email]
        for r in email_doc.get("recipients") or []:
            if r.get("email"):
                participants.append(r["email"].lower())

        conv = await get_or_create_conversation(
            db,
            user_id=user_id,
            account_id=account_id,
            provider_thread_id=thread_id,
            participants=participants,
            email_id=str(email_id),
            received_at=email_doc.get("received_at") or datetime.now(UTC),
        )
        conversation_id = str(conv["_id"])

        # Escalation: existing pending actions in conversation
        pending_count = await db.actions.count_documents(
            {
                "conversation_id": conversation_id,
                "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
            }
        )
        escalation = pending_count > 0

        pref_hint = None
        if important or trusted:
            pref_hint = f"Important senders: {important}; Trusted orgs: {trusted}"

        provider = prefs.get("ai_provider") or settings.ai_provider
        model = prefs.get("ai_model") or settings.ai_model
        # Prefer configured cloud AI unless the user explicitly wants local-only
        if (
            provider == "ollama"
            and settings.ai_provider == "openai_compatible"
            and not prefs.get("privacy_local_ai_preferred", False)
        ):
            provider = settings.ai_provider
            model = settings.ai_model
        ai = AIService(provider=provider, model=model)
        ai_result, ai_meta = await ai.classify_email(
            subject=subject,
            sender=sender,
            body_text=body,
            conversation_context=context,
            headers=email_doc.get("headers"),
            user_preferences_hint=pref_hint,
        )
        # Merge deterministic marketing signals into AI result for scoring
        if heuristics.get("is_marketing"):
            ai_result.is_marketing = True
        if heuristics.get("is_newsletter"):
            ai_result.is_newsletter = True
        if heuristics.get("is_automated"):
            ai_result.is_automated = True

        # Deterministic deadlines
        deadlines = extract_deadlines(
            f"{subject}\n{body}",
            email_received_at=email_doc.get("received_at") or datetime.now(UTC),
            timezone=user.get("timezone") or "UTC",
            ai_deadline=ai_result.deadline,
            ai_confidence=ai_result.deadline_confidence,
        )
        best = best_deadline(deadlines)
        deadline_dt = None
        deadline_verified = False
        if best and best.get("deadline"):
            try:
                deadline_dt = datetime.fromisoformat(
                    best["deadline"].replace("Z", "+00:00")
                )
                deadline_verified = bool(best.get("verified"))
            except ValueError:
                deadline_dt = None

        breakdown = calculate_priority(
            ai_result,
            is_important_sender=is_important,
            is_trusted_org=is_trusted,
            is_ignored_sender=is_ignored,
            conversation_escalation=escalation,
            email_received_at=email_doc.get("received_at"),
        )

        # Persist AI log
        await db.ai_processing_logs.insert_one(
            {
                "user_id": ObjectId(user_id),
                "email_id": email_id,
                "model": ai_meta.get("model"),
                "processing_time": ai_meta.get("processing_time"),
                "classification_result": ai_result.model_dump(),
                "confidence": ai_result.confidence,
                "token_usage": ai_meta.get("token_usage") or {},
                "created_at": datetime.now(UTC),
            }
        )

        # Actions / deadlines only for important mail (CRITICAL/HIGH by default)
        is_important_mail = breakdown.final_score >= min_important

        # Update email
        await db.emails.update_one(
            {"_id": email_id},
            {
                "$set": {
                    "classification": breakdown.category.value,
                    "priority_score": breakdown.final_score,
                    "ai_summary": ai_result.summary,
                    "classification_explanation": ai_result.reasoning
                    + (
                        [breakdown.override_reason]
                        if breakdown.override_reason
                        else []
                    ),
                    "ai_confidence": ai_result.confidence,
                    "requires_action": is_important_mail
                    and (
                        ai_result.requires_action or bool(ai_result.action_type)
                    ),
                    "extracted_deadlines": (
                        [d.model_dump() for d in deadlines] if is_important_mail else []
                    ),
                    "priority_breakdown": breakdown.model_dump(),
                    "conversation_id": conversation_id,
                    "processing_status": ProcessingStatus.COMPLETED.value,
                    "processed_at": datetime.now(UTC),
                }
            },
        )

        action_doc = None
        if is_important_mail:
            action_doc = merge_action_from_ai(
                ai_result,
                subject=subject,
                body=body,
                email_id=str(email_id),
                conversation_id=conversation_id,
                user_id=user_id,
                sender=sender_email,
                priority=breakdown.final_score,
                deadline=deadline_dt,
                deadline_verified=deadline_verified,
            )
        elif ai_result.requires_action or ai_result.action_type:
            logger.info(
                "action_suppressed_below_important",
                email_id=str(email_id),
                priority=breakdown.final_score,
                min_important=min_important,
            )

        outstanding: list[str] = list(conv.get("outstanding_actions") or [])
        if action_doc:
            action_doc["user_id"] = ObjectId(user_id)
            existing_action = await db.actions.find_one(
                {
                    "user_id": ObjectId(user_id),
                    "deduplication_key": action_doc["deduplication_key"],
                }
            )
            if existing_action:
                # Reassess existing action — never silently complete
                updates: dict[str, Any] = {
                    "updated_at": datetime.now(UTC),
                    "email_id": str(email_id),
                    "priority": max(
                        existing_action.get("priority", 0), breakdown.final_score
                    ),
                    "ai_explanation": action_doc.get("ai_explanation"),
                }
                if deadline_dt and (
                    not existing_action.get("deadline")
                    or deadline_dt < existing_action["deadline"]
                ):
                    updates["deadline"] = deadline_dt
                    updates["deadline_verified"] = deadline_verified
                if action_doc.get("suggested_resolution"):
                    updates["suggested_resolution"] = True
                    updates["suggested_resolution_reason"] = action_doc.get(
                        "suggested_resolution_reason"
                    )
                await db.actions.update_one(
                    {"_id": existing_action["_id"]}, {"$set": updates}
                )
                action_id = str(existing_action["_id"])
            else:
                result = await db.actions.insert_one(action_doc)
                action_id = str(result.inserted_id)
            if action_id not in outstanding:
                outstanding.append(action_id)

        await update_conversation_intelligence(
            db,
            conv["_id"],
            summary=ai_result.summary,
            latest_development=ai_result.summary,
            original_request=ai_result.action_description or ai_result.summary,
            priority=breakdown.final_score,
            deadline=deadline_dt,
            outstanding_action_ids=outstanding,
        )

        # Notifications
        await _schedule_notifications(
            db,
            user=user,
            email_doc=email_doc,
            classification=breakdown.category,
            priority=breakdown.final_score,
            summary=ai_result.summary,
            action_description=ai_result.action_description,
            deadline=deadline_dt,
            action_id=outstanding[-1] if outstanding else None,
        )

        logger.info(
            "email_processed",
            email_id=str(email_id),
            classification=breakdown.category.value,
            priority=breakdown.final_score,
        )
        return {
            "email_id": str(email_id),
            "classification": breakdown.category.value,
            "priority_score": breakdown.final_score,
        }

    except Exception as exc:
        logger.exception("email_processing_failed", email_id=str(email_id))
        await db.emails.update_one(
            {"_id": email_id},
            {
                "$set": {
                    "processing_status": ProcessingStatus.FAILED.value,
                    "processing_error": str(exc),
                }
            },
        )
        raise


async def _schedule_notifications(
    db: AsyncIOMotorDatabase,
    *,
    user: dict[str, Any],
    email_doc: dict[str, Any],
    classification: Classification,
    priority: int,
    summary: str,
    action_description: str | None,
    deadline: datetime | None,
    action_id: str | None,
) -> None:
    telegram = user.get("telegram") or {}
    whatsapp = user.get("whatsapp") or {}
    channels: list[str] = []
    if telegram.get("linked") and telegram.get("chat_id"):
        channels.append(NotificationChannel.TELEGRAM.value)
    if whatsapp.get("linked") and whatsapp.get("phone"):
        channels.append(NotificationChannel.WHATSAPP.value)
    if not channels:
        return

    prefs = (user.get("preferences") or {}).get("notifications") or {}
    settings = get_settings()
    now = datetime.now(UTC)
    sender = (email_doc.get("sender") or {}).get("email") or "Unknown"
    subject = email_doc.get("subject") or ""
    dashboard = f"{settings.frontend_url}/dashboard/emails/{email_doc['_id']}"

    notif_type = None
    if classification == Classification.CRITICAL and prefs.get("critical_immediate", True):
        notif_type = NotificationType.CRITICAL_ALERT
    elif classification == Classification.HIGH and prefs.get("high_prompt", True):
        notif_type = NotificationType.HIGH_ALERT
    # MEDIUM/LOW go to digests — scheduled separately

    if not notif_type:
        return

    payload = {
        "sender": sender,
        "subject": subject,
        "summary": summary,
        "action": action_description,
        "deadline": deadline.isoformat() if deadline else None,
        "priority": priority,
        "dashboard_url": dashboard,
        "classification": classification.value,
    }
    for channel in channels:
        dedup = f"{user['_id']}:{email_doc['_id']}:{notif_type.value}:{channel}"
        existing = await db.notifications.find_one({"deduplication_key": dedup})
        if existing:
            continue
        await db.notifications.insert_one(
            {
                "user_id": user["_id"],
                "action_id": ObjectId(action_id) if action_id else None,
                "email_id": email_doc["_id"],
                "notification_type": notif_type.value,
                "channel": channel,
                "payload": payload,
                "scheduled_at": now,
                "sent_at": None,
                "delivery_status": "scheduled",
                "deduplication_key": dedup,
                "created_at": now,
            }
        )
