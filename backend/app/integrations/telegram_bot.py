"""Telegram Bot API — notifications only; never touches email mailboxes."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import decrypt_token

logger = get_logger(__name__)

TELEGRAM_API = "https://api.telegram.org"


def resolve_user_bot_credentials(user: dict[str, Any] | None) -> tuple[str | None, str | None]:
    """Return (token, username) from user settings, falling back to env."""
    settings = get_settings()
    telegram = (user or {}).get("telegram") or {}
    token: str | None = None
    encrypted = telegram.get("bot_token_encrypted")
    if encrypted:
        try:
            token = decrypt_token(encrypted)
        except ValueError:
            logger.warning("telegram_token_decrypt_failed", user_id=str((user or {}).get("_id")))
            token = None
    username = (telegram.get("bot_username") or "").lstrip("@") or None
    if not token:
        token = settings.telegram_bot_token or None
    if not username:
        username = (settings.telegram_bot_username or "").lstrip("@") or None
    return token, username


class TelegramBot:
    def __init__(self, token: str | None = None, username: str | None = None):
        settings = get_settings()
        self.token = token or settings.telegram_bot_token
        self.username = username or settings.telegram_bot_username

    @property
    def enabled(self) -> bool:
        return bool(self.token)

    async def _call(self, method: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.token:
            logger.warning("telegram_not_configured")
            return {"ok": False, "description": "Telegram not configured"}
        url = f"{TELEGRAM_API}/bot{self.token}/{method}"
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(url, json=payload or {})
                try:
                    data = resp.json()
                except ValueError:
                    logger.warning(
                        "telegram_api_non_json",
                        method=method,
                        status=resp.status_code,
                    )
                    return {
                        "ok": False,
                        "description": f"Telegram API returned HTTP {resp.status_code}",
                    }
                if not data.get("ok"):
                    logger.warning("telegram_api_error", method=method, error=data)
                return data
        except httpx.HTTPError as exc:
            logger.warning("telegram_api_http_error", method=method, error=str(exc))
            return {"ok": False, "description": f"Could not reach Telegram API: {exc}"}

    async def get_me(self) -> dict[str, Any]:
        return await self._call("getMe")

    async def send_message(
        self,
        chat_id: int | str,
        text: str,
        parse_mode: str = "HTML",
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text[:4000],
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return await self._call("sendMessage", payload)


def action_keyboard(action_id: str) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "Done", "callback_data": f"act:done:{action_id}"},
                {"text": "Snooze 1d", "callback_data": f"act:snooze:{action_id}"},
                {"text": "Dismiss", "callback_data": f"act:dismiss:{action_id}"},
            ]
        ]
    }

    async def answer_callback(self, callback_query_id: str, text: str | None = None) -> dict[str, Any]:
        return await self._call(
            "answerCallbackQuery",
            {"callback_query_id": callback_query_id, "text": text},
        )

    async def get_updates(
        self, *, offset: int | None = None, timeout: int = 0, limit: int = 50
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"timeout": timeout, "limit": limit}
        if offset is not None:
            payload["offset"] = offset
        return await self._call("getUpdates", payload)

    async def delete_webhook(self, *, drop_pending_updates: bool = False) -> dict[str, Any]:
        return await self._call(
            "deleteWebhook",
            {"drop_pending_updates": drop_pending_updates},
        )


def format_critical_alert(
    *,
    sender: str,
    subject: str,
    summary: str,
    action: str | None,
    deadline: str | None,
    priority: int,
    dashboard_url: str,
) -> str:
    lines = [
        "<b>INBOX SENTINEL AI</b>",
        "",
        "<b>CRITICAL EMAIL DETECTED</b>",
        "",
        f"<b>Sender:</b> {sender}",
        f"<b>Subject:</b> {subject}",
        "",
        f"<b>AI Summary:</b>\n{summary}",
    ]
    if action:
        lines.extend(["", f"<b>Action Required:</b>\n{action}"])
    if deadline:
        lines.extend(["", f"<b>Deadline:</b>\n{deadline}"])
    lines.extend(
        [
            "",
            f"<b>Priority:</b> {priority}/100",
            "",
            f'<a href="{dashboard_url}">Open dashboard to review</a>',
        ]
    )
    return "\n".join(lines)


def format_high_alert(
    *,
    sender: str,
    subject: str,
    summary: str,
    priority: int,
    dashboard_url: str,
) -> str:
    return (
        f"<b>INBOX SENTINEL AI</b>\n\n"
        f"<b>HIGH PRIORITY EMAIL</b>\n\n"
        f"<b>Sender:</b> {sender}\n"
        f"<b>Subject:</b> {subject}\n\n"
        f"{summary}\n\n"
        f"Priority: {priority}/100\n\n"
        f'<a href="{dashboard_url}">Open dashboard</a>'
    )


HELP_TEXT = """<b>INBOX SENTINEL AI</b> commands:

/start — Link or confirm your account
/help — Show this help
/urgent — Critical & high priority emails
/today — Today's important emails
/deadlines — Upcoming deadlines
/pending — Pending actions
/summary — Intelligence briefing
/status — Sync & account status
/settings — Notification preferences

This bot never sends, replies to, or modifies your emails.
"""


async def handle_command(
    command: str,
    chat_id: int,
    user_context: dict[str, Any] | None,
    data_fetcher: Any,
) -> str:
    """Dispatch Telegram commands. data_fetcher provides user-scoped data."""
    cmd = command.split()[0].lower().split("@")[0]
    if cmd == "/help":
        return HELP_TEXT
    if cmd == "/start":
        if user_context and user_context.get("linked"):
            return "Your Telegram is linked to INBOX SENTINEL AI. Use /help for commands."
        return (
            "Welcome to INBOX SENTINEL AI.\n\n"
            "To link your account, open Settings in the dashboard and enter the link code "
            "with: /start <code>"
        )
    if not user_context or not user_context.get("linked"):
        return "Please link your account first via the dashboard Settings page."

    if cmd == "/urgent":
        items = await data_fetcher.urgent(user_context["user_id"])
        if not items:
            return "No critical or high-priority emails right now."
        lines = ["<b>Urgent emails</b>", ""]
        for i in items[:10]:
            lines.append(f"• [{i['classification']}] {i['subject'][:80]} ({i['priority_score']})")
        return "\n".join(lines)

    if cmd == "/today":
        items = await data_fetcher.today(user_context["user_id"])
        return f"Today: {len(items)} important emails.\n" + "\n".join(
            f"• {i['subject'][:80]}" for i in items[:10]
        )

    if cmd == "/deadlines":
        items = await data_fetcher.deadlines(user_context["user_id"])
        if not items:
            return "No upcoming deadlines."
        return "<b>Upcoming deadlines</b>\n\n" + "\n".join(
            f"• {i['description'][:60]} — {i.get('deadline')}" for i in items[:10]
        )

    if cmd == "/pending":
        items = await data_fetcher.pending(user_context["user_id"])
        return f"Pending actions: {len(items)}\n" + "\n".join(
            f"• {i['description'][:80]}" for i in items[:10]
        )

    if cmd == "/summary":
        return await data_fetcher.summary(user_context["user_id"])

    if cmd == "/status":
        return await data_fetcher.status(user_context["user_id"])

    if cmd == "/settings":
        return "Manage notification settings in the web dashboard → Settings."

    return "Unknown command. Try /help."
