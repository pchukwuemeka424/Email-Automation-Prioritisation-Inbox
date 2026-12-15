"""WhatsApp Cloud API client — alerts only; never touches email mailboxes."""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.core.logging import get_logger
from app.core.security import decrypt_token

logger = get_logger(__name__)

GRAPH_API = "https://graph.facebook.com/v21.0"


def normalize_phone(raw: str) -> str:
    """Normalize to digits-only E.164 without leading +."""
    digits = re.sub(r"\D", "", (raw or "").strip())
    if digits.startswith("00"):
        digits = digits[2:]
    return digits


def resolve_user_whatsapp_credentials(
    user: dict[str, Any] | None,
) -> tuple[str | None, str | None]:
    """Return (access_token, phone_number_id) from user settings."""
    whatsapp = (user or {}).get("whatsapp") or {}
    token: str | None = None
    encrypted = whatsapp.get("access_token_encrypted")
    if encrypted:
        try:
            token = decrypt_token(encrypted)
        except ValueError:
            logger.warning(
                "whatsapp_token_decrypt_failed",
                user_id=str((user or {}).get("_id")),
            )
            token = None
    phone_number_id = (whatsapp.get("phone_number_id") or "").strip() or None
    return token, phone_number_id


class WhatsAppClient:
    def __init__(
        self,
        access_token: str | None = None,
        phone_number_id: str | None = None,
    ):
        self.access_token = access_token
        self.phone_number_id = phone_number_id

    @property
    def enabled(self) -> bool:
        return bool(self.access_token and self.phone_number_id)

    async def _call(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not self.access_token:
            return {"ok": False, "error": {"message": "WhatsApp not configured"}}
        url = f"{GRAPH_API}/{path.lstrip('/')}"
        headers = {"Authorization": f"Bearer {self.access_token}"}
        async with httpx.AsyncClient(timeout=30) as client:
            if method.upper() == "GET":
                resp = await client.get(url, headers=headers, params=params)
            else:
                resp = await client.post(url, headers=headers, json=json_body or {})
            data = resp.json()
            if resp.status_code >= 400 or data.get("error"):
                logger.warning("whatsapp_api_error", path=path, error=data)
                return {"ok": False, "error": data.get("error") or data, "status": resp.status_code}
            return {"ok": True, "result": data}

    async def validate_credentials(self) -> dict[str, Any]:
        if not self.phone_number_id:
            return {"ok": False, "error": {"message": "phone_number_id required"}}
        return await self._call(
            "GET",
            self.phone_number_id,
            params={"fields": "display_phone_number,verified_name,quality_rating"},
        )

    async def send_text(self, to_phone: str, body: str) -> dict[str, Any]:
        if not self.enabled:
            return {"ok": False, "error": {"message": "WhatsApp not configured"}}
        to = normalize_phone(to_phone)
        if len(to) < 8:
            return {"ok": False, "error": {"message": "Invalid destination phone"}}
        return await self._call(
            "POST",
            f"{self.phone_number_id}/messages",
            json_body={
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "text",
                "text": {"preview_url": False, "body": body[:4000]},
            },
        )


def format_whatsapp_critical(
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
        "INBOX SENTINEL AI",
        "",
        "CRITICAL EMAIL DETECTED",
        "",
        f"Sender: {sender}",
        f"Subject: {subject}",
        "",
        f"AI Summary:\n{summary}",
    ]
    if action:
        lines.extend(["", f"Action Required:\n{action}"])
    if deadline:
        lines.extend(["", f"Deadline:\n{deadline}"])
    lines.extend(["", f"Priority: {priority}/100", "", f"Open: {dashboard_url}"])
    return "\n".join(lines)


def format_whatsapp_high(
    *,
    sender: str,
    subject: str,
    summary: str,
    priority: int,
    dashboard_url: str,
) -> str:
    return (
        "INBOX SENTINEL AI\n\n"
        "HIGH PRIORITY EMAIL\n\n"
        f"Sender: {sender}\n"
        f"Subject: {subject}\n\n"
        f"{summary}\n\n"
        f"Priority: {priority}/100\n\n"
        f"Open: {dashboard_url}"
    )


def strip_html(text: str) -> str:
    """Rough HTML → plain text for WhatsApp."""
    cleaned = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    cleaned = re.sub(r"</p>", "\n", cleaned, flags=re.I)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = cleaned.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    return cleaned.strip()
