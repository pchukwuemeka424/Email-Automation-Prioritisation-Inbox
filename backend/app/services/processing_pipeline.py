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
from app.core.field_crypto import decrypt_email_doc, encrypt_field
from app.core.logging import get_logger
from app.models.enums import (
    ActionStatus,
    Classification,
    ConversationStatus,
    DeliveryStatus,
    NotificationChannel,
    NotificationType,
    ProcessingStatus,
)
from app.services.conversation_status import infer_thread_state
from app.schemas.ai import AIClassificationResult
from app.services.action_detection import infer_requires_action, merge_action_from_ai
from app.services.reminder_service import notification_channels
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

INTELLIGENCE_SCHEMA = 2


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

    await db.emails.update_one(
        {"_id": email_id},
        {"$set": {"processing_status": ProcessingStatus.PROCESSING.value}},
    )

    try:
        email_doc = decrypt_email_doc(email_doc) or email_doc
        sender = email_doc.get("sender") or {}
        sender_email = (sender.get("email") or "").lower()
        subject = email_doc.get("subject") or ""
        body = email_doc.get("body_text") or ""
        correction_kinds = {
            c.get("kind")
            async for c in db.corrections.find(
                {
                    "user_id": ObjectId(user_id) if ObjectId.is_valid(user_id) else user["_id"],
                    "$or": [
                        {"email_id": email_id},
                        {"sender_email": sender_email, "kind": {"$in": ["always_vip", "not_important"]}},
                    ],
                }
            )
        }
        ignored = [s.lower() for s in prefs.get("ignored_senders") or []]
        important = [s.lower() for s in prefs.get("important_senders") or []]
        trusted = [s.lower() for s in prefs.get("trusted_organisations") or []]

        is_ignored = sender_email in ignored or any(
            sender_email.endswith("@" + d.lstrip("@")) for d in ignored if "@" not in d or d.startswith("@")
        )
        is_important = sender_email in important or "always_vip" in correction_kinds
        is_trusted = any(t in sender_email for t in trusted)
        if "not_important" in correction_kinds:
            is_ignored = True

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
                        "ai_summary": encrypt_field(
                            "Skipped — promotional, newsletter, or ignored sender."
                        ),
                        "classification_explanation": [
                            "Excluded by important-only pre-filter (no AI run)."
                        ],
                        "ai_confidence": 1.0,
                        "requires_action": False,
                        "extracted_deadlines": [],
                        "processing_status": ProcessingStatus.SKIPPED.value,
                        "processed_at": datetime.now(UTC),
                        "intelligence_schema": INTELLIGENCE_SCHEMA,
                        "nearest_deadline": None,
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

        # Deterministic deadlines — include the AI summary so relative windows
        # mentioned only in analysis ("14 days from acceptance") are still captured.
        deadlines = extract_deadlines(
            f"{subject}\n{body}\n{ai_result.summary or ''}",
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
            correction_not_important="not_important" in correction_kinds,
            correction_always_vip="always_vip" in correction_kinds,
            correction_wrong_deadline="wrong_deadline" in correction_kinds,
            correction_not_action="not_action" in correction_kinds,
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

        # Track actions/deadlines for any non-noise classification. The inbox
        # already surfaces MEDIUM/LOW mail; gating follow-ups to HIGH (75+) left
        # Needs Action / Upcoming empty even when the model described an obligation.
        track_obligations = breakdown.category != Classification.UNIMPORTANT
        requires_action = (
            track_obligations
            and "not_action" not in correction_kinds
            and infer_requires_action(ai_result, subject=subject, body=body)
        )

        # Update email
        await db.emails.update_one(
            {"_id": email_id},
            {
                "$set": {
                    "classification": breakdown.category.value,
                    "priority_score": breakdown.final_score,
                    "ai_summary": encrypt_field(ai_result.summary),
                    "classification_explanation": ai_result.reasoning
                    + (
                        [breakdown.override_reason]
                        if breakdown.override_reason
                        else []
                    ),
                    "ai_confidence": ai_result.confidence,
                    "requires_action": requires_action,
                    "extracted_deadlines": (
                        [d.model_dump() for d in deadlines] if track_obligations else []
                    ),
                    "nearest_deadline": deadline_dt if track_obligations else None,
                    "priority_breakdown": breakdown.model_dump(),
                    "conversation_id": conversation_id,
                    "processing_status": ProcessingStatus.COMPLETED.value,
                    "processed_at": datetime.now(UTC),
                    "intelligence_schema": INTELLIGENCE_SCHEMA,
                }
            },
        )

        action_doc = None
        if track_obligations:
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
                "action_suppressed_unimportant",
                email_id=str(email_id),
                classification=breakdown.category.value,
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
        action_docs = []
        for raw_id in outstanding:
            if ObjectId.is_valid(str(raw_id)):
                found = await db.actions.find_one({"_id": ObjectId(str(raw_id))})
                if found:
                    action_docs.append(found)
        thread_state = infer_thread_state(
            outstanding_actions=action_docs,
            requires_action=requires_action,
            action_type=ai_result.action_type.value if ai_result.action_type else None,
        )
        conv_status = ConversationStatus.WAITING if thread_state["status"] == "waiting" else ConversationStatus.OPEN
        await update_conversation_intelligence(
            db,
            conv["_id"],
            summary=ai_result.summary,
            latest_development=ai_result.summary,
            original_request=ai_result.action_description or ai_result.summary,
            priority=breakdown.final_score,
            deadline=deadline_dt,
            outstanding_action_ids=outstanding,
            status=conv_status,
        )
        await db.conversations.update_one(
            {"_id": conv["_id"]},
            {
                "$set": {
                    "waiting_on": thread_state.get("waiting_on"),
                    "suggested_status": thread_state.get("suggested_status"),
                }
            },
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
            requires_action=requires_action,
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
            "requires_action": requires_action,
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


async def _insert_notification(
    db: AsyncIOMotorDatabase,
    *,
    user: dict[str, Any],
    email_doc: dict[str, Any],
    action_id: str | None,
    notif_type: NotificationType,
    channel: str,
    payload: dict[str, Any],
    now: datetime,
) -> None:
    dedup = f"{user['_id']}:{email_doc['_id']}:{notif_type.value}:{channel}"
    existing = await db.notifications.find_one({"deduplication_key": dedup})
    if existing:
        return
    in_app = channel == NotificationChannel.IN_APP.value
    await db.notifications.insert_one(
        {
            "user_id": user["_id"],
            "action_id": ObjectId(action_id) if action_id and ObjectId.is_valid(action_id) else None,
            "email_id": email_doc["_id"],
            "notification_type": notif_type.value,
            "channel": channel,
            "payload": payload,
            "scheduled_at": now,
            "sent_at": now if in_app else None,
            "delivery_status": (
                DeliveryStatus.SENT.value if in_app else DeliveryStatus.SCHEDULED.value
            ),
            "deduplication_key": dedup,
            "created_at": now,
        }
    )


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
    requires_action: bool = False,
) -> None:
    channels = notification_channels(user)
    prefs = (user.get("preferences") or {}).get("notifications") or {}
    settings = get_settings()
    now = datetime.now(UTC)
    sender = (email_doc.get("sender") or {}).get("email") or "Unknown"
    subject = email_doc.get("subject") or ""
    dashboard = f"{settings.frontend_url}/dashboard/emails/{email_doc['_id']}"

    payload = {
        "sender": sender,
        "subject": subject,
        "summary": summary,
        "action": action_description,
        "deadline": deadline.isoformat() if deadline else None,
        "priority": priority,
        "dashboard_url": dashboard,
        "classification": classification.value,
        "text": summary,
    }

    alert_type = None
    if classification == Classification.CRITICAL and prefs.get("critical_immediate", True):
        alert_type = NotificationType.CRITICAL_ALERT
    elif classification == Classification.HIGH and prefs.get("high_prompt", True):
        alert_type = NotificationType.HIGH_ALERT

    for channel in channels:
        if alert_type:
            await _insert_notification(
                db,
                user=user,
                email_doc=email_doc,
                action_id=action_id,
                notif_type=alert_type,
                channel=channel,
                payload=payload,
                now=now,
            )
        # In-app history should still populate when messenger channels are unlinked.
        if channel == NotificationChannel.IN_APP.value:
            if requires_action:
                await _insert_notification(
                    db,
                    user=user,
                    email_doc=email_doc,
                    action_id=action_id,
                    notif_type=NotificationType.ACTION_UPDATE,
                    channel=channel,
                    payload=payload,
                    now=now,
                )
            if deadline:
                await _insert_notification(
                    db,
                    user=user,
                    email_doc=email_doc,
                    action_id=action_id,
                    notif_type=NotificationType.DEADLINE_REMINDER,
                    channel=channel,
                    payload=payload,
                    now=now,
                )


async def reconcile_email_intelligence(
    db: AsyncIOMotorDatabase,
    email_doc: dict[str, Any],
    user: dict[str, Any],
) -> dict[str, Any]:
    """Re-derive actions, deadlines, and in-app alerts from stored AI output."""
    email_doc = decrypt_email_doc(email_doc) or email_doc
    if email_doc.get("intelligence_schema") == INTELLIGENCE_SCHEMA:
        return {"email_id": str(email_doc["_id"]), "skipped": True}

    status = email_doc.get("processing_status")
    classification = email_doc.get("classification")
    if status == ProcessingStatus.SKIPPED.value or classification == Classification.UNIMPORTANT.value:
        await db.emails.update_one(
            {"_id": email_doc["_id"]},
            {
                "$set": {
                    "requires_action": False,
                    "extracted_deadlines": [],
                    "nearest_deadline": None,
                    "intelligence_schema": INTELLIGENCE_SCHEMA,
                }
            },
        )
        return {"email_id": str(email_doc["_id"]), "skipped_noise": True}

    log = await db.ai_processing_logs.find_one(
        {"email_id": email_doc["_id"]},
        sort=[("created_at", -1)],
    )
    raw = (log or {}).get("classification_result")
    if not raw:
        return await process_email(db, email_doc, user)

    try:
        ai_result = AIClassificationResult.model_validate(raw)
    except Exception:
        return await process_email(db, email_doc, user)

    subject = email_doc.get("subject") or ""
    body = email_doc.get("body_text") or ""
    sender_email = ((email_doc.get("sender") or {}).get("email") or "").lower()
    conversation_id = (
        str(email_doc["conversation_id"]) if email_doc.get("conversation_id") else None
    )
    deadlines = extract_deadlines(
        f"{subject}\n{body}\n{ai_result.summary or ''}\n{email_doc.get('ai_summary') or ''}",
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
            deadline_dt = datetime.fromisoformat(best["deadline"].replace("Z", "+00:00"))
            deadline_verified = bool(best.get("verified"))
        except ValueError:
            deadline_dt = None

    category_value = classification or Classification.MEDIUM.value
    try:
        category = Classification(category_value)
    except ValueError:
        category = Classification.MEDIUM
    track_obligations = category != Classification.UNIMPORTANT
    requires_action = track_obligations and infer_requires_action(
        ai_result, subject=subject, body=body
    )
    await db.emails.update_one(
        {"_id": email_doc["_id"]},
        {
            "$set": {
                "requires_action": requires_action,
                "extracted_deadlines": [d.model_dump() for d in deadlines]
                if track_obligations
                else [],
                "nearest_deadline": deadline_dt if track_obligations else None,
                "intelligence_schema": INTELLIGENCE_SCHEMA,
            }
        },
    )

    action_id = None
    if track_obligations:
        action_doc = merge_action_from_ai(
            ai_result,
            subject=subject,
            body=body,
            email_id=str(email_doc["_id"]),
            conversation_id=conversation_id,
            user_id=str(user["_id"]),
            sender=sender_email,
            priority=int(email_doc.get("priority_score") or 0),
            deadline=deadline_dt,
            deadline_verified=deadline_verified,
        )
        if action_doc:
            action_doc["user_id"] = user["_id"]
            existing_action = await db.actions.find_one(
                {
                    "user_id": user["_id"],
                    "deduplication_key": action_doc["deduplication_key"],
                }
            )
            if existing_action:
                action_id = str(existing_action["_id"])
                updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
                if deadline_dt and not existing_action.get("deadline"):
                    updates["deadline"] = deadline_dt
                    updates["deadline_verified"] = deadline_verified
                await db.actions.update_one(
                    {"_id": existing_action["_id"]}, {"$set": updates}
                )
            else:
                result = await db.actions.insert_one(action_doc)
                action_id = str(result.inserted_id)

    await _schedule_notifications(
        db,
        user=user,
        email_doc=email_doc,
        classification=category,
        priority=int(email_doc.get("priority_score") or 0),
        summary=ai_result.summary or email_doc.get("ai_summary") or "",
        action_description=ai_result.action_description,
        deadline=deadline_dt,
        action_id=action_id,
        requires_action=requires_action,
    )
    return {
        "email_id": str(email_doc["_id"]),
        "requires_action": requires_action,
        "action_id": action_id,
        "deadline": deadline_dt.isoformat() if deadline_dt else None,
    }


async def backfill_intelligence(db: AsyncIOMotorDatabase, *, limit: int = 40) -> dict[str, Any]:
    """Upgrade already-processed mail so Actions / Deadlines / Alerts can populate."""
    cursor = (
        db.emails.find(
            {
                "processing_status": {
                    "$in": [
                        ProcessingStatus.COMPLETED.value,
                        ProcessingStatus.SKIPPED.value,
                    ]
                },
                "$or": [
                    {"intelligence_schema": {"$exists": False}},
                    {"intelligence_schema": {"$lt": INTELLIGENCE_SCHEMA}},
                ],
            }
        )
        .sort("received_at", -1)
        .limit(limit)
    )
    updated = 0
    errors = 0
    async for email_doc in cursor:
        user = await db.users.find_one({"_id": email_doc.get("user_id")})
        if not user:
            continue
        try:
            await reconcile_email_intelligence(db, email_doc, user)
            updated += 1
        except Exception:
            errors += 1
            logger.exception(
                "intelligence_backfill_failed", email_id=str(email_doc.get("_id"))
            )
    remaining = await db.emails.count_documents(
        {
            "processing_status": {
                "$in": [
                    ProcessingStatus.COMPLETED.value,
                    ProcessingStatus.SKIPPED.value,
                ]
            },
            "$or": [
                {"intelligence_schema": {"$exists": False}},
                {"intelligence_schema": {"$lt": INTELLIGENCE_SCHEMA}},
            ],
        }
    )
    logger.info("intelligence_backfill", updated=updated, errors=errors, remaining=remaining)
    return {"updated": updated, "errors": errors, "remaining": remaining}
