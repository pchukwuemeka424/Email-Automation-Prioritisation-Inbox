"""Authentication and session management."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.models.enums import AIProvider, UserRole
from app.schemas.auth import RegisterRequest, TokenResponse


DEFAULT_PREFERENCES = {
    "monitoring_frequency_seconds": 120,
    "priority_thresholds": {
        "critical": 90,
        "high": 75,
        "medium": 45,
        "low": 20,
    },
    "notifications": {
        "critical_immediate": True,
        "high_prompt": True,
        "medium_in_digest": True,
        "low_in_daily": True,
        "daily_briefing_enabled": True,
        "daily_briefing_time": "08:00",
        "deadline_reminders": [7, 3, 1, 0],
        "working_hours_start": "09:00",
        "working_hours_end": "18:00",
        "quiet_hours_enabled": False,
    },
    "important_senders": [],
    "trusted_organisations": [],
    "ignored_senders": [],
    "ai_provider": AIProvider.OPENAI_COMPATIBLE.value,
    "ai_model": "openai/gpt-4o-mini",
    "data_retention_days": 365,
    "privacy_local_ai_preferred": False,
    # When true: skip promo/spam at sync+AI and hide UNIMPORTANT from inbox lists
    "important_only": True,
}


def empty_telegram() -> dict[str, Any]:
    """Telegram stub without null link_code (avoids unique-index collisions)."""
    return {"chat_id": None, "linked": False}


def empty_whatsapp() -> dict[str, Any]:
    """WhatsApp stub without null link_code (avoids unique-index collisions)."""
    return {
        "linked": False,
        "phone": None,
        "phone_number_id": None,
        "display_phone_number": None,
        "access_token_encrypted": None,
    }


class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


async def register_user(db: AsyncIOMotorDatabase, data: RegisterRequest) -> dict[str, Any]:
    existing = await db.users.find_one({"email": data.email.lower()})
    if existing:
        raise AuthError("Email already registered", 409)

    now = datetime.now(UTC)
    doc = {
        "email": data.email.lower(),
        "password_hash": hash_password(data.password),
        "full_name": data.full_name.strip(),
        "role": UserRole.USER.value,
        "timezone": data.timezone,
        "preferences": DEFAULT_PREFERENCES.copy(),
        "auth_providers": ["password"],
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
        raise AuthError("Email already registered", 409) from exc
    doc["_id"] = result.inserted_id
    return doc


async def authenticate(
    db: AsyncIOMotorDatabase,
    email: str,
    password: str,
    mfa_code: str | None = None,
) -> dict[str, Any]:
    user = await db.users.find_one({"email": email.lower(), "is_active": True})
    if not user or not verify_password(password, user["password_hash"]):
        raise AuthError("Invalid email or password", 401)

    if needs_rehash(user["password_hash"]):
        await db.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"password_hash": hash_password(password)}},
        )

    if user.get("mfa_enabled"):
        if not mfa_code:
            raise AuthError("MFA code required", 401)
        from app.core.totp import verify_totp

        secret = user.get("mfa_secret") or ""
        if not verify_totp(secret, mfa_code):
            raise AuthError("Invalid MFA code", 401)

    return user


async def issue_tokens(db: AsyncIOMotorDatabase, user: dict[str, Any]) -> TokenResponse:
    settings = get_settings()
    user_id = str(user["_id"])
    access = create_access_token(user_id, role=user.get("role", "user"))
    refresh, jti = create_refresh_token(user_id)
    payload = decode_token(refresh)
    family = payload["family"]
    expires_at = datetime.fromtimestamp(payload["exp"], tz=UTC)

    await db.refresh_tokens.insert_one(
        {
            "jti": jti,
            "user_id": ObjectId(user_id),
            "family": family,
            "revoked": False,
            "expires_at": expires_at,
            "created_at": datetime.now(UTC),
        }
    )

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_expire_minutes * 60,
    )


async def rotate_refresh_token(db: AsyncIOMotorDatabase, refresh_token: str) -> TokenResponse:
    try:
        payload = decode_token(refresh_token)
    except ValueError as exc:
        raise AuthError("Invalid refresh token", 401) from exc

    if payload.get("type") != "refresh":
        raise AuthError("Invalid token type", 401)

    jti = payload["jti"]
    family = payload["family"]
    user_id = payload["sub"]

    stored = await db.refresh_tokens.find_one({"jti": jti})
    if not stored or stored.get("revoked"):
        # Possible reuse attack — revoke entire family
        await db.refresh_tokens.update_many(
            {"family": family},
            {"$set": {"revoked": True}},
        )
        raise AuthError("Refresh token revoked", 401)

    await db.refresh_tokens.update_one({"jti": jti}, {"$set": {"revoked": True}})

    user = await db.users.find_one({"_id": ObjectId(user_id), "is_active": True})
    if not user:
        raise AuthError("User not found", 401)

    settings = get_settings()
    access = create_access_token(user_id, role=user.get("role", "user"))
    new_refresh, new_jti = create_refresh_token(user_id, family_id=family)
    new_payload = decode_token(new_refresh)

    await db.refresh_tokens.insert_one(
        {
            "jti": new_jti,
            "user_id": ObjectId(user_id),
            "family": family,
            "revoked": False,
            "expires_at": datetime.fromtimestamp(new_payload["exp"], tz=UTC),
            "created_at": datetime.now(UTC),
        }
    )

    return TokenResponse(
        access_token=access,
        refresh_token=new_refresh,
        expires_in=settings.access_token_expire_minutes * 60,
    )


async def logout(db: AsyncIOMotorDatabase, refresh_token: str) -> None:
    try:
        payload = decode_token(refresh_token)
        await db.refresh_tokens.update_one(
            {"jti": payload["jti"]},
            {"$set": {"revoked": True}},
        )
    except ValueError:
        pass


async def request_password_reset(db: AsyncIOMotorDatabase, email: str) -> str | None:
    user = await db.users.find_one({"email": email.lower(), "is_active": True})
    if not user:
        return None
    token = create_password_reset_token(str(user["_id"]))
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    settings = get_settings()
    await db.password_reset_tokens.insert_one(
        {
            "user_id": user["_id"],
            "token_hash": token_hash,
            "used": False,
            "expires_at": datetime.now(UTC)
            + timedelta(minutes=settings.password_reset_expire_minutes),
            "created_at": datetime.now(UTC),
        }
    )
    return token


async def confirm_password_reset(
    db: AsyncIOMotorDatabase, token: str, new_password: str
) -> None:
    try:
        payload = decode_token(token)
    except ValueError as exc:
        raise AuthError("Invalid or expired reset token", 400) from exc

    if payload.get("type") != "password_reset":
        raise AuthError("Invalid token type", 400)

    token_hash = hashlib.sha256(token.encode()).hexdigest()
    stored = await db.password_reset_tokens.find_one(
        {"token_hash": token_hash, "used": False}
    )
    if not stored:
        raise AuthError("Reset token already used or invalid", 400)

    await db.users.update_one(
        {"_id": ObjectId(payload["sub"])},
        {
            "$set": {
                "password_hash": hash_password(new_password),
                "updated_at": datetime.now(UTC),
            }
        },
    )
    await db.password_reset_tokens.update_one(
        {"_id": stored["_id"]}, {"$set": {"used": True}}
    )
    # Revoke all refresh tokens
    await db.refresh_tokens.update_many(
        {"user_id": ObjectId(payload["sub"])},
        {"$set": {"revoked": True}},
    )


def user_to_response(user: dict[str, Any], access: dict[str, Any] | None = None) -> dict[str, Any]:
    telegram = user.get("telegram") or {}
    whatsapp = user.get("whatsapp") or {}
    access = access or {}
    return {
        "id": str(user["_id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user.get("role", "user"),
        "timezone": user.get("timezone", "UTC"),
        "mfa_enabled": bool(user.get("mfa_enabled")),
        "telegram_linked": bool(telegram.get("linked")),
        "whatsapp_linked": bool(whatsapp.get("linked") and whatsapp.get("phone")),
        "created_at": user["created_at"],
        "workspace_id": access.get("workspace_id"),
        "workspace_role": access.get("workspace_role"),
        "share_full_body": access.get("share_full_body", True),
        "can_view_body": access.get("can_view_body", True),
    }
