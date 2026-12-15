"""Google Sign-In + Gmail connect (read-only) helpers."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.security import encrypt_token, hash_password
from app.models.enums import EmailProvider, SyncStatus, UserRole
from app.services.auth_service import (
    DEFAULT_PREFERENCES,
    empty_telegram,
    empty_whatsapp,
    issue_tokens,
)


async def get_or_create_google_user(
    db: AsyncIOMotorDatabase,
    *,
    email: str,
    full_name: str,
) -> dict[str, Any]:
    email = email.lower().strip()
    user = await db.users.find_one({"email": email})
    now = datetime.now(UTC)
    if user:
        if not user.get("is_active", True):
            raise ValueError("This account is disabled. Contact an administrator.")
        providers = set(user.get("auth_providers") or [])
        providers.add("google")
        await db.users.update_one(
            {"_id": user["_id"]},
            {
                "$set": {
                    "auth_providers": list(providers),
                    "updated_at": now,
                    **(
                        {"full_name": full_name}
                        if full_name and not user.get("full_name")
                        else {}
                    ),
                }
            },
        )
        return await db.users.find_one({"_id": user["_id"]})  # type: ignore[return-value]

    doc = {
        "email": email,
        # Random unusable password — Google users sign in via OAuth
        "password_hash": hash_password(secrets.token_urlsafe(48)),
        "full_name": full_name or email.split("@")[0],
        "role": UserRole.USER.value,
        "timezone": "UTC",
        "preferences": DEFAULT_PREFERENCES.copy(),
        "auth_providers": ["google"],
        "mfa_enabled": False,
        "mfa_secret": None,
        "telegram": empty_telegram(),
        "whatsapp": empty_whatsapp(),
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = await db.users.insert_one(doc)
    except DuplicateKeyError as exc:
        # Race with parallel sign-in — reload existing user
        existing = await db.users.find_one({"email": email})
        if existing and existing.get("is_active", True):
            return existing
        raise ValueError("Could not create account; try again.") from exc
    doc["_id"] = result.inserted_id
    return doc


class MailboxOwnedError(ValueError):
    """Raised when another user already connected this mailbox."""


async def upsert_gmail_account(
    db: AsyncIOMotorDatabase,
    *,
    user_id: ObjectId,
    email_address: str,
    access_token: str,
    refresh_token: str | None,
    expires_in: int,
    scopes: list[str],
    display_name: str | None = None,
) -> ObjectId:
    now = datetime.now(UTC)
    email_address = email_address.lower()
    # Each Gmail mailbox belongs to at most one app user
    foreign = await db.email_accounts.find_one(
        {
            "provider": EmailProvider.GMAIL.value,
            "provider_account_id": email_address,
            "user_id": {"$ne": user_id},
        }
    )
    if foreign:
        raise MailboxOwnedError(
            "This Gmail mailbox is already connected to another Inbox Sentinel account. "
            "Sign in with that account, or disconnect it there first."
        )
    existing = await db.email_accounts.find_one(
        {
            "user_id": user_id,
            "provider": EmailProvider.GMAIL.value,
            "provider_account_id": email_address,
        }
    )
    updates: dict[str, Any] = {
        "user_id": user_id,
        "provider": EmailProvider.GMAIL.value,
        "provider_account_id": email_address,
        "email_address": email_address,
        "display_name": display_name or email_address,
        "encrypted_access_token": encrypt_token(access_token),
        "token_expiry": now + timedelta(seconds=expires_in),
        "granted_scopes": scopes,
        "sync_status": SyncStatus.PENDING.value,
        "error_message": None,
        "updated_at": now,
    }
    # Never wipe an existing refresh token when Google omits a new one
    if refresh_token:
        updates["encrypted_refresh_token"] = encrypt_token(refresh_token)

    if existing:
        # Keep history cursor / initial_sync_done so reconnect does not re-backfill
        await db.email_accounts.update_one({"_id": existing["_id"]}, {"$set": updates})
        return existing["_id"]

    updates.update(
        {
            "encrypted_refresh_token": encrypt_token(refresh_token)
            if refresh_token
            else None,
            "sync_cursor": {},
            "initial_sync_done": False,
            "last_synced_at": None,
            "created_at": now,
        }
    )
    result = await db.email_accounts.insert_one(updates)
    return result.inserted_id


async def create_login_exchange_code(
    db: AsyncIOMotorDatabase,
    user: dict[str, Any],
) -> str:
    """Issue a short-lived one-time code the frontend exchanges for JWTs."""
    tokens = await issue_tokens(db, user)
    code = secrets.token_urlsafe(32)
    await db.oauth_login_codes.insert_one(
        {
            "code": code,
            "user_id": user["_id"],
            "access_token": tokens.access_token,
            "refresh_token": tokens.refresh_token,
            "expires_in": tokens.expires_in,
            "used": False,
            "expires_at": datetime.now(UTC) + timedelta(minutes=5),
            "created_at": datetime.now(UTC),
        }
    )
    return code


async def exchange_login_code(db: AsyncIOMotorDatabase, code: str) -> dict[str, Any]:
    doc = await db.oauth_login_codes.find_one(
        {
            "code": code,
            "used": False,
            "expires_at": {"$gt": datetime.now(UTC)},
        }
    )
    if not doc:
        raise ValueError("Invalid or expired login code")
    await db.oauth_login_codes.update_one({"_id": doc["_id"]}, {"$set": {"used": True}})
    return {
        "access_token": doc["access_token"],
        "refresh_token": doc["refresh_token"],
        "token_type": "bearer",
        "expires_in": doc["expires_in"],
    }
