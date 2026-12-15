"""WhatsApp Cloud API credentials and phone linking."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, Database, audit_log
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import encrypt_token, generate_telegram_link_code
from app.integrations.whatsapp_client import (
    WhatsAppClient,
    normalize_phone,
    resolve_user_whatsapp_credentials,
)

router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])
logger = get_logger(__name__)

_COLD_NUMBER_HINT = (
    "Meta often blocks freeform messages until the person messages your business "
    "WhatsApp number first (24-hour customer-care window), or until you use an "
    "approved template. Open a chat with the business display number shown above, "
    "send any message, then click Send verification code again — or enter the "
    "code shown below to finish linking."
)


class WhatsAppStatusResponse(BaseModel):
    configured: bool
    linked: bool
    phone_number_id: str | None = None
    display_phone_number: str | None = None
    linked_phone: str | None = None
    token_hint: str | None = None
    pending_verification: bool = False
    # Set on link/start only — not persisted into GET /status.
    delivery_ok: bool | None = None
    delivery_message: str | None = None
    # Shown in Settings when Cloud API delivery fails (settings-only fallback).
    verification_code: str | None = None
    # Development only — never returned on successful production delivery.
    debug_code: str | None = None


class WhatsAppCredentialsUpdate(BaseModel):
    access_token: str = Field(min_length=20, max_length=512)
    phone_number_id: str = Field(min_length=5, max_length=64)


class WhatsAppLinkStart(BaseModel):
    phone: str = Field(min_length=8, max_length=32)


class WhatsAppLinkVerify(BaseModel):
    code: str = Field(min_length=4, max_length=16)


def _token_hint(token: str | None) -> str | None:
    if not token or len(token) < 8:
        return None
    return f"…{token[-4:]}"


def _meta_error_message(error: Any) -> str:
    if isinstance(error, dict):
        parts = [
            str(error.get("message") or "").strip(),
            str(error.get("error_user_msg") or "").strip(),
        ]
        code = error.get("code")
        subcode = error.get("error_subcode")
        suffix = []
        if code is not None:
            suffix.append(f"code={code}")
        if subcode is not None:
            suffix.append(f"subcode={subcode}")
        base = " — ".join(p for p in parts if p) or "WhatsApp API error"
        if suffix:
            return f"{base} ({', '.join(suffix)})"
        return base
    return str(error) if error else "WhatsApp API error"


def _looks_like_window_or_template_block(error: Any) -> bool:
    """Heuristic for Meta 24h-window / template / undeliverable failures."""
    if not isinstance(error, dict):
        return False
    code = error.get("code")
    # Common Cloud API codes for outside window / undeliverable / policy.
    if code in {131047, 131026, 131051, 130472, 131000, 100}:
        return True
    blob = " ".join(
        str(error.get(k) or "")
        for k in ("message", "error_user_msg", "type", "fbtrace_id")
    ).lower()
    needles = (
        "24 hour",
        "24-hour",
        "re-engagement",
        "template",
        "outside the allowed window",
        "not in an allowed",
        "undeliverable",
        "experimental number",
    )
    return any(n in blob for n in needles)


def _status_from_user(
    user: dict[str, Any],
    *,
    delivery_ok: bool | None = None,
    delivery_message: str | None = None,
    verification_code: str | None = None,
    debug_code: str | None = None,
) -> WhatsAppStatusResponse:
    whatsapp = user.get("whatsapp") or {}
    token, phone_number_id = resolve_user_whatsapp_credentials(user)
    expires = whatsapp.get("link_code_expires")
    if expires is not None and getattr(expires, "tzinfo", None) is None:
        expires = expires.replace(tzinfo=UTC)
    pending = bool(
        whatsapp.get("link_code")
        and expires
        and expires > datetime.now(UTC)
        and not whatsapp.get("linked")
    )
    return WhatsAppStatusResponse(
        configured=bool(token and phone_number_id),
        linked=bool(whatsapp.get("linked") and whatsapp.get("phone")),
        phone_number_id=phone_number_id,
        display_phone_number=whatsapp.get("display_phone_number"),
        linked_phone=whatsapp.get("phone") if whatsapp.get("linked") else None,
        token_hint=_token_hint(token) if whatsapp.get("access_token_encrypted") else None,
        pending_verification=pending,
        delivery_ok=delivery_ok,
        delivery_message=delivery_message,
        verification_code=verification_code,
        debug_code=debug_code,
    )


@router.get("/status", response_model=WhatsAppStatusResponse)
async def whatsapp_status(user: CurrentUser):
    return _status_from_user(user)


@router.put("/credentials", response_model=WhatsAppStatusResponse)
async def save_credentials(
    data: WhatsAppCredentialsUpdate,
    user: CurrentUser,
    db: Database,
):
    token = data.access_token.strip()
    phone_number_id = data.phone_number_id.strip()
    client = WhatsAppClient(access_token=token, phone_number_id=phone_number_id)
    validation = await client.validate_credentials()
    if not validation.get("ok"):
        err = validation.get("error") or {}
        message = err.get("message") if isinstance(err, dict) else str(err)
        raise HTTPException(
            400,
            detail=message
            or "Invalid WhatsApp credentials. Check access token and phone number ID.",
        )
    result = validation.get("result") or {}
    display = result.get("display_phone_number")

    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "whatsapp.access_token_encrypted": encrypt_token(token),
                "whatsapp.phone_number_id": phone_number_id,
                "whatsapp.display_phone_number": display,
                "updated_at": datetime.now(UTC),
            }
        },
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="whatsapp_credentials_configure",
        resource="whatsapp",
        outcome="success",
        metadata={"phone_number_id": phone_number_id},
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return _status_from_user(refreshed or user)


@router.delete("/credentials", response_model=WhatsAppStatusResponse)
async def clear_credentials(user: CurrentUser, db: Database):
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$unset": {
                "whatsapp.access_token_encrypted": "",
                "whatsapp.phone_number_id": "",
                "whatsapp.display_phone_number": "",
                "whatsapp.link_code": "",
                "whatsapp.link_code_expires": "",
            },
            "$set": {
                "whatsapp.linked": False,
                "whatsapp.phone": None,
                "updated_at": datetime.now(UTC),
            },
        },
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="whatsapp_credentials_clear",
        resource="whatsapp",
        outcome="success",
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return _status_from_user(refreshed or user)


@router.post("/link/start", response_model=WhatsAppStatusResponse)
async def start_link(data: WhatsAppLinkStart, user: CurrentUser, db: Database):
    token, phone_number_id = resolve_user_whatsapp_credentials(user)
    if not token or not phone_number_id:
        raise HTTPException(
            400,
            detail="Save WhatsApp access token and phone number ID before linking.",
        )
    phone = normalize_phone(data.phone)
    if len(phone) < 8:
        raise HTTPException(400, detail="Enter a valid WhatsApp phone with country code.")

    code = generate_telegram_link_code()
    expires = datetime.now(UTC) + timedelta(minutes=10)

    # Persist pending code first so the user can still verify if Cloud API
    # blocks outbound freeform text (cold numbers / 24h window).
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "whatsapp.phone": phone,
                "whatsapp.linked": False,
                "whatsapp.link_code": code,
                "whatsapp.link_code_expires": expires,
                "updated_at": datetime.now(UTC),
            }
        },
    )

    client = WhatsAppClient(access_token=token, phone_number_id=phone_number_id)
    body = (
        "INBOX SENTINEL AI\n\n"
        f"Your verification code is: {code}\n\n"
        "Enter this code in Settings to link WhatsApp alerts.\n"
        "Code expires in 10 minutes."
    )
    sent = await client.send_text(phone, body)
    refreshed = await db.users.find_one({"_id": user["_id"]})
    is_dev = get_settings().app_env == "development"

    if not sent.get("ok"):
        err = sent.get("error") or {}
        meta_msg = _meta_error_message(err)
        delivery_message = f"Could not deliver WhatsApp OTP: {meta_msg}. {_COLD_NUMBER_HINT}"
        # Keep heuristic for logs / future template-based send path.
        if _looks_like_window_or_template_block(err):
            logger.info(
                "whatsapp_link_likely_outside_session_window",
                user_id=str(user["_id"]),
                phone=phone[-4:],
            )
        logger.warning(
            "whatsapp_link_code_delivery_failed",
            user_id=str(user["_id"]),
            phone=phone[-4:],
            error=err if isinstance(err, dict) else str(err),
        )
        return _status_from_user(
            refreshed or user,
            delivery_ok=False,
            delivery_message=delivery_message,
            verification_code=code,
            debug_code=code if is_dev else None,
        )

    logger.info("whatsapp_link_code_sent", user_id=str(user["_id"]), phone=phone[-4:])
    return _status_from_user(
        refreshed or user,
        delivery_ok=True,
        delivery_message=(
            "Verification code sent on WhatsApp. Enter it below to finish linking."
        ),
        debug_code=code if is_dev else None,
    )


@router.post("/link/verify", response_model=WhatsAppStatusResponse)
async def verify_link(data: WhatsAppLinkVerify, user: CurrentUser, db: Database):
    whatsapp = user.get("whatsapp") or {}
    code = data.code.strip().upper()
    expected = (whatsapp.get("link_code") or "").upper()
    expires = whatsapp.get("link_code_expires")
    if not expected or not expires:
        raise HTTPException(400, detail="No pending WhatsApp verification. Send a code first.")
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires < datetime.now(UTC):
        raise HTTPException(400, detail="Verification code expired. Send a new code.")
    if code != expected:
        raise HTTPException(400, detail="Invalid verification code.")

    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "whatsapp.linked": True,
                "updated_at": datetime.now(UTC),
            },
            "$unset": {
                "whatsapp.link_code": "",
                "whatsapp.link_code_expires": "",
            },
        },
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="whatsapp_link",
        resource="whatsapp",
        outcome="success",
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return _status_from_user(refreshed or user)


@router.delete("/link", response_model=WhatsAppStatusResponse)
async def unlink_whatsapp(user: CurrentUser, db: Database):
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "whatsapp.linked": False,
                "whatsapp.phone": None,
                "updated_at": datetime.now(UTC),
            },
            "$unset": {
                "whatsapp.link_code": "",
                "whatsapp.link_code_expires": "",
            },
        },
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="whatsapp_unlink",
        resource="whatsapp",
        outcome="success",
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return _status_from_user(refreshed or user)
