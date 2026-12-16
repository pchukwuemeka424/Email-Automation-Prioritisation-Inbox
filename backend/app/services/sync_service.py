"""
Email synchronisation — Gmail History API / Outlook Delta + polling fallback.

Idempotent, checkpoint-persisted, read-only.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from tenacity import retry, retry_if_not_exception_type, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.field_crypto import encrypt_field
from app.core.security import decrypt_token, encrypt_token
from app.integrations.gmail_client import (
    GmailRateLimitError,
    GmailReadOnlyClient,
    initial_sync_query,
    normalize_gmail_message,
    should_skip_gmail_labels,
)
from app.integrations.outlook_client import (
    OutlookReadOnlyClient,
    initial_sync_filter,
    normalize_outlook_message,
    should_skip_outlook_message,
)
from app.models.enums import EmailProvider, ProcessingStatus, SyncStatus

logger = get_logger(__name__)


async def _normalize_outlook_with_attachments(
    client: OutlookReadOnlyClient, raw: dict[str, Any]
) -> dict[str, Any]:
    if raw.get("hasAttachments") and raw.get("id"):
        try:
            listing = await client.list_attachments(raw["id"])
            raw = {
                **raw,
                "attachments_normalized": [
                    {
                        "filename": item.get("name") or "attachment",
                        "mime_type": item.get("contentType"),
                        "size": item.get("size"),
                        "attachment_id": item.get("id"),
                    }
                    for item in (listing.get("value") or [])
                    if not item.get("isInline")
                ],
            }
        except Exception:
            logger.warning("outlook_attachments_failed", message_id=raw.get("id"))
    return normalize_outlook_message(raw)


async def _get_decrypted_tokens(account: dict[str, Any]) -> tuple[str, str | None]:
    access = decrypt_token(account["encrypted_access_token"])
    refresh = None
    if account.get("encrypted_refresh_token"):
        refresh = decrypt_token(account["encrypted_refresh_token"])
    return access, refresh


async def _persist_tokens(
    db: AsyncIOMotorDatabase,
    account_id: ObjectId,
    access: str,
    refresh: str | None,
    expiry: datetime | None,
) -> None:
    updates: dict[str, Any] = {
        "encrypted_access_token": encrypt_token(access),
        "updated_at": datetime.now(UTC),
    }
    if refresh:
        updates["encrypted_refresh_token"] = encrypt_token(refresh)
    if expiry:
        updates["token_expiry"] = expiry
    await db.email_accounts.update_one({"_id": account_id}, {"$set": updates})


async def upsert_email(
    db: AsyncIOMotorDatabase,
    *,
    user_id: ObjectId,
    account_id: ObjectId,
    provider: str,
    normalized: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """Insert email if new. Returns (doc, created)."""
    existing = await db.emails.find_one(
        {
            "account_id": account_id,
            "provider_message_id": normalized["provider_message_id"],
        }
    )
    if existing:
        return existing, False

    now = datetime.now(UTC)
    doc = {
        "user_id": user_id,
        "account_id": account_id,
        "provider": provider,
        "provider_message_id": normalized["provider_message_id"],
        "provider_thread_id": normalized.get("provider_thread_id"),
        "sender": normalized.get("sender"),
        "recipients": normalized.get("recipients") or [],
        "subject": normalized.get("subject"),
        "body_text": encrypt_field(normalized.get("body_text")),
        "body_html_sanitized": encrypt_field(normalized.get("body_html_sanitized")),
        "snippet": encrypt_field(normalized.get("snippet")),
        "received_at": normalized.get("received_at"),
        "attachments": normalized.get("attachments") or [],
        "headers": normalized.get("headers") or {},
        "provider_web_link": normalized.get("provider_web_link"),
        "label_ids": normalized.get("label_ids") or [],
        "gmail_categories": normalized.get("gmail_categories") or [],
        "classification": None,
        "priority_score": None,
        "ai_summary": None,
        "requires_action": False,
        "processing_status": ProcessingStatus.PENDING.value,
        "created_at": now,
    }
    result = await db.emails.insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc, True


@retry(
    wait=wait_exponential(min=5, max=120),
    stop=stop_after_attempt(3),
    retry=retry_if_not_exception_type(GmailRateLimitError),
    reraise=True,
)
async def sync_gmail_account(db: AsyncIOMotorDatabase, account: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    account_id = account["_id"]
    user_id = account["user_id"]
    await db.email_accounts.update_one(
        {"_id": account_id},
        {"$set": {"sync_status": SyncStatus.SYNCING.value}},
    )

    access, refresh = await _get_decrypted_tokens(account)
    client = GmailReadOnlyClient(access, refresh)
    created_count = 0
    new_email_ids: list[str] = []

    try:
        # Refresh token if needed
        if account.get("token_expiry") and account["token_expiry"] < datetime.now(UTC) + timedelta(minutes=5):
            new_access, expiry = client.refresh_access_token()
            await _persist_tokens(db, account_id, new_access, refresh, expiry)

        cursor = account.get("sync_cursor") or {}
        history_id = cursor.get("history_id")

        if not history_id or not account.get("initial_sync_done"):
            # Initial historical sync — resume from saved page token when rate-limited
            query = initial_sync_query(settings.email_initial_sync_days)
            page_token = cursor.get("page_token")
            while True:
                listing = await client.list_message_ids(
                    query=query,
                    page_token=page_token,
                    max_results=min(settings.email_sync_batch_size, 25),
                )
                for item in listing.get("messages") or []:
                    # Skip messages already stored (idempotent resume)
                    existing = await db.emails.find_one(
                        {
                            "account_id": account_id,
                            "provider_message_id": item["id"],
                        },
                        {"_id": 1},
                    )
                    if existing:
                        continue
                    raw = await client.get_message(item["id"])
                    if settings.skip_promotions and should_skip_gmail_labels(
                        raw.get("labelIds")
                    ):
                        await asyncio.sleep(0.05)
                        continue
                    normalized = normalize_gmail_message(raw)
                    doc, created = await upsert_email(
                        db,
                        user_id=user_id,
                        account_id=account_id,
                        provider=EmailProvider.GMAIL.value,
                        normalized=normalized,
                    )
                    if created:
                        created_count += 1
                        new_email_ids.append(str(doc["_id"]))
                    # Pace fetches to stay under Gmail per-user query quota
                    await asyncio.sleep(0.2)
                page_token = listing.get("nextPageToken")
                await db.email_accounts.update_one(
                    {"_id": account_id},
                    {
                        "$set": {
                            "sync_cursor": {
                                "page_token": page_token,
                                "phase": "initial",
                            },
                            "error_message": None,
                        }
                    },
                )
                if not page_token:
                    break

            profile = await client.get_profile()
            history_id = str(profile.get("historyId") or "")
            await db.email_accounts.update_one(
                {"_id": account_id},
                {
                    "$set": {
                        "initial_sync_done": True,
                        "sync_cursor": {"history_id": history_id},
                        "sync_status": SyncStatus.IDLE.value,
                        "last_synced_at": datetime.now(UTC),
                        "error_message": None,
                    }
                },
            )
        else:
            # Incremental via History API
            try:
                page_token = None
                latest_history = history_id
                while True:
                    history = await client.get_history(history_id, page_token=page_token)
                    for record in history.get("history") or []:
                        for added in record.get("messagesAdded") or []:
                            msg = added.get("message") or {}
                            mid = msg.get("id")
                            if not mid:
                                continue
                            # History stubs often include labelIds — skip junk early
                            stub_labels = msg.get("labelIds")
                            if settings.skip_promotions and should_skip_gmail_labels(
                                stub_labels
                            ):
                                continue
                            raw = await client.get_message(mid)
                            if settings.skip_promotions and should_skip_gmail_labels(
                                raw.get("labelIds")
                            ):
                                continue
                            normalized = normalize_gmail_message(raw)
                            doc, created = await upsert_email(
                                db,
                                user_id=user_id,
                                account_id=account_id,
                                provider=EmailProvider.GMAIL.value,
                                normalized=normalized,
                            )
                            if created:
                                created_count += 1
                                new_email_ids.append(str(doc["_id"]))
                    if history.get("historyId"):
                        latest_history = str(history["historyId"])
                    page_token = history.get("nextPageToken")
                    if not page_token:
                        break
                await db.email_accounts.update_one(
                    {"_id": account_id},
                    {
                        "$set": {
                            "sync_cursor": {"history_id": latest_history},
                            "sync_status": SyncStatus.IDLE.value,
                            "last_synced_at": datetime.now(UTC),
                            "error_message": None,
                        }
                    },
                )
            except Exception as exc:
                # Expired history ID — full reconcile
                if "404" in str(exc) or "historyId" in str(exc).lower():
                    logger.warning("gmail_history_expired", account_id=str(account_id))
                    await db.email_accounts.update_one(
                        {"_id": account_id},
                        {"$set": {"initial_sync_done": False, "sync_cursor": {}}},
                    )
                    return await sync_gmail_account(db, await db.email_accounts.find_one({"_id": account_id}))
                raise

        # Persist refreshed tokens if client refreshed during calls
        if client.access_token != access:
            await _persist_tokens(db, account_id, client.access_token, refresh, None)

        return {"created": created_count, "email_ids": new_email_ids, "provider": "gmail"}

    except GmailRateLimitError as exc:
        logger.warning("gmail_sync_rate_limited", account_id=str(account_id))
        await db.email_accounts.update_one(
            {"_id": account_id},
            {
                "$set": {
                    "sync_status": SyncStatus.ERROR.value,
                    "error_message": str(exc)[:500],
                }
            },
        )
        raise
    except Exception as exc:
        logger.exception("gmail_sync_failed", account_id=str(account_id))
        await db.email_accounts.update_one(
            {"_id": account_id},
            {
                "$set": {
                    "sync_status": SyncStatus.ERROR.value,
                    "error_message": str(exc)[:500],
                }
            },
        )
        raise


@retry(wait=wait_exponential(min=2, max=60), stop=stop_after_attempt(5), reraise=True)
async def sync_outlook_account(db: AsyncIOMotorDatabase, account: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    account_id = account["_id"]
    user_id = account["user_id"]
    await db.email_accounts.update_one(
        {"_id": account_id},
        {"$set": {"sync_status": SyncStatus.SYNCING.value}},
    )

    access, refresh = await _get_decrypted_tokens(account)
    client = OutlookReadOnlyClient(access, refresh)
    created_count = 0
    new_email_ids: list[str] = []

    try:
        if account.get("token_expiry") and account["token_expiry"] < datetime.now(UTC) + timedelta(minutes=5):
            new_access, expiry = await client.refresh_access_token()
            await _persist_tokens(
                db, account_id, new_access, client.refresh_token, expiry
            )

        cursor = account.get("sync_cursor") or {}
        delta_link = cursor.get("delta_link")

        if not account.get("initial_sync_done"):
            skip = 0
            filter_q = initial_sync_filter(settings.email_initial_sync_days)
            while True:
                listing = await client.list_messages(
                    top=settings.email_sync_batch_size,
                    skip=skip,
                    filter_query=filter_q,
                )
                messages = listing.get("value") or []
                for raw in messages:
                    if settings.skip_promotions and should_skip_outlook_message(raw):
                        continue
                    normalized = await _normalize_outlook_with_attachments(client, raw)
                    doc, created = await upsert_email(
                        db,
                        user_id=user_id,
                        account_id=account_id,
                        provider=EmailProvider.OUTLOOK.value,
                        normalized=normalized,
                    )
                    if created:
                        created_count += 1
                        new_email_ids.append(str(doc["_id"]))
                if not listing.get("@odata.nextLink") or not messages:
                    break
                skip += len(messages)

            # Seed delta
            delta = await client.delta_messages()
            while "@odata.nextLink" in delta:
                for raw in delta.get("value") or []:
                    if raw.get("@removed"):
                        continue
                    if not raw.get("id"):
                        continue
                    # Skip full body during seed if incomplete
                delta = await client.delta_messages(delta["@odata.nextLink"])
            new_delta = delta.get("@odata.deltaLink")
            await db.email_accounts.update_one(
                {"_id": account_id},
                {
                    "$set": {
                        "initial_sync_done": True,
                        "sync_cursor": {"delta_link": new_delta},
                        "sync_status": SyncStatus.IDLE.value,
                        "last_synced_at": datetime.now(UTC),
                        "error_message": None,
                    }
                },
            )
        else:
            link = delta_link
            latest_delta = delta_link
            while link:
                delta = await client.delta_messages(link)
                for raw in delta.get("value") or []:
                    if raw.get("@removed"):
                        # Never treat removal as action completion
                        continue
                    if not raw.get("subject") and raw.get("id"):
                        raw = await client.get_message(raw["id"])
                    if settings.skip_promotions and should_skip_outlook_message(raw):
                        continue
                    normalized = await _normalize_outlook_with_attachments(client, raw)
                    doc, created = await upsert_email(
                        db,
                        user_id=user_id,
                        account_id=account_id,
                        provider=EmailProvider.OUTLOOK.value,
                        normalized=normalized,
                    )
                    if created:
                        created_count += 1
                        new_email_ids.append(str(doc["_id"]))
                if delta.get("@odata.nextLink"):
                    link = delta["@odata.nextLink"]
                else:
                    latest_delta = delta.get("@odata.deltaLink")
                    link = None
            await db.email_accounts.update_one(
                {"_id": account_id},
                {
                    "$set": {
                        "sync_cursor": {"delta_link": latest_delta},
                        "sync_status": SyncStatus.IDLE.value,
                        "last_synced_at": datetime.now(UTC),
                        "error_message": None,
                    }
                },
            )

        if client.access_token != access:
            await _persist_tokens(
                db, account_id, client.access_token, client.refresh_token, None
            )

        return {"created": created_count, "email_ids": new_email_ids, "provider": "outlook"}

    except Exception as exc:
        logger.exception("outlook_sync_failed", account_id=str(account_id))
        # Delta token expired — reset
        if "syncStateNotFound" in str(exc) or "410" in str(exc):
            await db.email_accounts.update_one(
                {"_id": account_id},
                {"$set": {"initial_sync_done": False, "sync_cursor": {}}},
            )
        await db.email_accounts.update_one(
            {"_id": account_id},
            {
                "$set": {
                    "sync_status": SyncStatus.ERROR.value,
                    "error_message": str(exc)[:500],
                }
            },
        )
        raise


async def sync_account(db: AsyncIOMotorDatabase, account_id: str) -> dict[str, Any]:
    account = await db.email_accounts.find_one({"_id": ObjectId(account_id)})
    if not account:
        raise ValueError("Account not found")
    if account["provider"] == EmailProvider.GMAIL.value:
        return await sync_gmail_account(db, account)
    if account["provider"] == EmailProvider.OUTLOOK.value:
        return await sync_outlook_account(db, account)
    raise ValueError(f"Unknown provider: {account['provider']}")
