"""Telegram account linking and webhook."""

from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, Database, audit_log
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import encrypt_token, generate_telegram_link_code
from app.integrations.telegram_bot import (
    HELP_TEXT,
    TelegramBot,
    handle_command,
    resolve_user_bot_credentials,
)
from app.models.enums import ActionStatus
from app.schemas.accounts import TelegramLinkResponse

router = APIRouter(prefix="/telegram", tags=["telegram"])
logger = get_logger(__name__)


class TelegramStatusResponse(BaseModel):
    configured: bool
    linked: bool
    bot_username: str | None = None
    token_hint: str | None = None
    polling_enabled: bool = False


class TelegramBotConfigUpdate(BaseModel):
    bot_token: str = Field(min_length=20, max_length=200)
    bot_username: str = Field(min_length=3, max_length=64)


class TelegramDataFetcher:
    def __init__(self, db):
        self.db = db

    async def urgent(self, user_id: str):
        return await self.db.emails.find(
            {
                "user_id": ObjectId(user_id),
                "classification": {"$in": ["CRITICAL", "HIGH"]},
            }
        ).sort("priority_score", -1).limit(10).to_list(10)

    async def today(self, user_id: str):
        start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        return await self.db.emails.find(
            {
                "user_id": ObjectId(user_id),
                "received_at": {"$gte": start},
                "classification": {"$in": ["CRITICAL", "HIGH", "MEDIUM"]},
            }
        ).sort("priority_score", -1).limit(20).to_list(20)

    async def deadlines(self, user_id: str):
        return await self.db.actions.find(
            {
                "user_id": ObjectId(user_id),
                "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
                "deadline": {"$ne": None},
            }
        ).sort("deadline", 1).limit(10).to_list(10)

    async def pending(self, user_id: str):
        return await self.db.actions.find(
            {
                "user_id": ObjectId(user_id),
                "status": {"$in": [ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value]},
            }
        ).sort("priority", -1).limit(10).to_list(10)

    async def summary(self, user_id: str) -> str:
        pending = await self.pending(user_id)
        urgent = await self.urgent(user_id)
        return (
            f"<b>Summary</b>\n\n"
            f"Urgent emails: {len(urgent)}\n"
            f"Pending actions: {len(pending)}"
        )

    async def status(self, user_id: str) -> str:
        accounts = await self.db.email_accounts.find(
            {"user_id": ObjectId(user_id)}
        ).to_list(20)
        if not accounts:
            return "No email accounts connected."
        lines = ["<b>Account status</b>", ""]
        for a in accounts:
            lines.append(
                f"• {a.get('email_address')}: {a.get('sync_status')} "
                f"(last sync: {a.get('last_synced_at')})"
            )
        return "\n".join(lines)


def _token_hint(token: str | None) -> str | None:
    if not token or len(token) < 8:
        return None
    return f"…{token[-4:]}"


async def process_telegram_update(
    db,
    update: dict[str, Any],
    *,
    bot_token: str | None = None,
) -> dict[str, Any]:
    """Handle one Telegram update (webhook or long-poll)."""
    message = update.get("message") or {}
    text = (message.get("text") or "").strip()
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not text or not chat_id:
        return {"ok": True}

    fetcher = TelegramDataFetcher(db)
    reply_token = bot_token

    # Link flow: /start <code>
    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        if len(parts) == 2:
            code = parts[1].strip().upper()
            user = await db.users.find_one(
                {
                    "telegram.link_code": code,
                    "telegram.link_code_expires": {"$gt": datetime.now(UTC)},
                }
            )
            if user:
                user_token, _ = resolve_user_bot_credentials(user)
                reply_token = user_token or reply_token
                bot = TelegramBot(token=reply_token)
                await db.users.update_one(
                    {"_id": user["_id"]},
                    {
                        "$set": {
                            "telegram.chat_id": chat_id,
                            "telegram.linked": True,
                            "updated_at": datetime.now(UTC),
                        },
                        "$unset": {
                            "telegram.link_code": "",
                            "telegram.link_code_expires": "",
                        },
                    },
                )
                await bot.send_message(
                    chat_id,
                    "Linked successfully. You will receive intelligent email alerts. /help",
                )
                logger.info("telegram_linked", user_id=str(user["_id"]), chat_id=chat_id)
                return {"ok": True, "linked": True}
            bot = TelegramBot(token=reply_token)
            await bot.send_message(chat_id, "Invalid or expired link code.")
            return {"ok": True, "linked": False}

    user = await db.users.find_one({"telegram.chat_id": chat_id, "telegram.linked": True})
    if user:
        user_token, _ = resolve_user_bot_credentials(user)
        reply_token = user_token or reply_token
    bot = TelegramBot(token=reply_token)
    ctx = (
        {"linked": True, "user_id": str(user["_id"])}
        if user
        else {"linked": False}
    )
    if text.startswith("/"):
        reply = await handle_command(text, chat_id, ctx, fetcher)
    else:
        reply = HELP_TEXT
    await bot.send_message(chat_id, reply)
    return {"ok": True}


def _status_from_user(user: dict[str, Any]) -> TelegramStatusResponse:
    settings = get_settings()
    telegram = user.get("telegram") or {}
    token, username = resolve_user_bot_credentials(user)
    return TelegramStatusResponse(
        configured=bool(token),
        linked=bool(telegram.get("linked") and telegram.get("chat_id")),
        bot_username=username,
        token_hint=_token_hint(token) if token else None,
        polling_enabled=bool(token and settings.telegram_use_polling),
    )


@router.get("/status", response_model=TelegramStatusResponse)
async def telegram_status(user: CurrentUser):
    return _status_from_user(user)


@router.put("/bot", response_model=TelegramStatusResponse)
async def save_bot_config(
    data: TelegramBotConfigUpdate,
    user: CurrentUser,
    db: Database,
):
    token = data.bot_token.strip()
    username = data.bot_username.strip().lstrip("@")
    bot = TelegramBot(token=token, username=username)
    me = await bot.get_me()
    if not me.get("ok"):
        raise HTTPException(
            400,
            detail=me.get("description")
            or "Invalid Telegram bot token. Check the token from @BotFather.",
        )
    api_username = ((me.get("result") or {}).get("username") or "").lstrip("@")
    if api_username and username.lower() != api_username.lower():
        # Prefer the authoritative username from Telegram
        username = api_username

    await bot.delete_webhook(drop_pending_updates=False)
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "telegram.bot_token_encrypted": encrypt_token(token),
                "telegram.bot_username": username,
                "updated_at": datetime.now(UTC),
            }
        },
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="telegram_bot_configure",
        resource="telegram",
        outcome="success",
        metadata={"bot_username": username},
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return _status_from_user(refreshed or user)


@router.delete("/bot", response_model=TelegramStatusResponse)
async def clear_bot_config(user: CurrentUser, db: Database):
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$unset": {
                "telegram.bot_token_encrypted": "",
                "telegram.bot_username": "",
            },
            "$set": {"updated_at": datetime.now(UTC)},
        },
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="telegram_bot_clear",
        resource="telegram",
        outcome="success",
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return _status_from_user(refreshed or user)


@router.post("/link", response_model=TelegramLinkResponse)
async def create_link_code(user: CurrentUser, db: Database):
    token, username = resolve_user_bot_credentials(user)
    if not token:
        raise HTTPException(
            400,
            detail=(
                "Add your Telegram bot token and username in Settings before linking."
            ),
        )
    if not username:
        raise HTTPException(
            400,
            detail="Add your Telegram bot username in Settings before linking.",
        )
    code = generate_telegram_link_code()
    expires = datetime.now(UTC) + timedelta(minutes=10)
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "telegram.link_code": code,
                "telegram.link_code_expires": expires,
                "updated_at": datetime.now(UTC),
            }
        },
    )
    return TelegramLinkResponse(
        link_code=code,
        bot_username=username,
        deep_link=f"https://t.me/{username}?start={code}",
        expires_in_seconds=600,
    )


@router.delete("/link")
async def unlink_telegram(user: CurrentUser, db: Database):
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "telegram.chat_id": None,
                "telegram.linked": False,
                "updated_at": datetime.now(UTC),
            },
            "$unset": {
                "telegram.link_code": "",
                "telegram.link_code_expires": "",
            },
        },
    )
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="telegram_unlink",
        resource="telegram",
        outcome="success",
    )
    return {"message": "Telegram unlinked"}


@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    db: Database,
    x_telegram_bot_api_secret_token: str | None = Header(None),
):
    settings = get_settings()
    if settings.telegram_webhook_secret:
        if x_telegram_bot_api_secret_token != settings.telegram_webhook_secret:
            raise HTTPException(403, detail="Invalid webhook secret")

    update: dict[str, Any] = await request.json()
    return await process_telegram_update(
        db, update, bot_token=settings.telegram_bot_token or None
    )
