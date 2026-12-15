"""
Gmail API read-only client.

ABSOLUTE RESTRICTION: This client exposes ONLY read operations.
No send, modify, delete, archive, label, draft, or mark-as-read methods.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from app.core.config import get_settings
from app.core.logging import get_logger
from app.security.readonly_guard import (
    ReadOnlyViolationError,
    assert_no_prohibited_methods,
    readonly_only,
    validate_gmail_scopes,
)
from app.services.email_parser import (
    extract_snippet,
    html_to_text,
    parse_address,
    parse_address_list,
    sanitize_html,
)

logger = get_logger(__name__)

GMAIL_API = "https://gmail.googleapis.com/gmail/v1"
TOKEN_URI = "https://oauth2.googleapis.com/token"
AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"


class GmailRateLimitError(Exception):
    """Gmail per-user query quota exceeded — caller must back off."""


class GmailReadOnlyClient:
    """Read-only Gmail client. Mutation methods intentionally absent."""

    ALLOWED_SCOPES = ("https://www.googleapis.com/auth/gmail.readonly",)

    def __init__(self, access_token: str, refresh_token: str | None = None):
        settings = get_settings()
        validate_gmail_scopes(list(self.ALLOWED_SCOPES))
        self._credentials = Credentials(
            token=access_token,
            refresh_token=refresh_token,
            token_uri=TOKEN_URI,
            client_id=settings.google_client_id,
            client_secret=settings.google_client_secret,
            scopes=list(self.ALLOWED_SCOPES),
        )
        assert_no_prohibited_methods(self, context="GmailReadOnlyClient")

    @readonly_only
    def refresh_access_token(self) -> tuple[str, datetime | None]:
        if not self._credentials.refresh_token:
            raise ReadOnlyViolationError("No refresh token available")
        self._credentials.refresh(Request())
        expiry = self._credentials.expiry
        if expiry and expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        return self._credentials.token, expiry

    @property
    def access_token(self) -> str:
        return self._credentials.token

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._credentials.token}"}
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.get(f"{GMAIL_API}{path}", headers=headers, params=params)
            if resp.status_code == 401 and self._credentials.refresh_token:
                self.refresh_access_token()
                headers["Authorization"] = f"Bearer {self._credentials.token}"
                resp = await client.get(f"{GMAIL_API}{path}", headers=headers, params=params)
            if resp.status_code in (403, 429) and self._is_rate_limited(resp):
                raise GmailRateLimitError(
                    "Gmail API rate limit exceeded — retry in about a minute"
                )
            if resp.status_code == 429:
                raise GmailRateLimitError("Gmail API rate limited")
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    def _is_rate_limited(resp: httpx.Response) -> bool:
        body = resp.text or ""
        return any(
            marker in body
            for marker in (
                "rateLimitExceeded",
                "RATE_LIMIT_EXCEEDED",
                "Quota exceeded",
                "userRateLimitExceeded",
            )
        )

    @readonly_only
    async def get_profile(self) -> dict[str, Any]:
        return await self._get("/users/me/profile")

    @readonly_only
    async def list_message_ids(
        self,
        *,
        query: str | None = None,
        page_token: str | None = None,
        max_results: int = 50,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"maxResults": max_results}
        if query:
            params["q"] = query
        if page_token:
            params["pageToken"] = page_token
        return await self._get("/users/me/messages", params)

    @readonly_only
    async def get_message(self, message_id: str, format: str = "full") -> dict[str, Any]:
        return await self._get(f"/users/me/messages/{message_id}", {"format": format})

    @readonly_only
    async def get_history(
        self,
        start_history_id: str,
        *,
        page_token: str | None = None,
        history_types: list[str] | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "startHistoryId": start_history_id,
            "historyTypes": history_types or ["messageAdded"],
        }
        if page_token:
            params["pageToken"] = page_token
        return await self._get("/users/me/history", params)

    @readonly_only
    async def watch(self, topic_name: str) -> dict[str, Any]:
        """Register Gmail push notifications (read-only watch)."""
        headers = {"Authorization": f"Bearer {self._credentials.token}"}
        body = {"topicName": topic_name, "labelIds": ["INBOX"]}
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{GMAIL_API}/users/me/watch",
                headers=headers,
                json=body,
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    def build_authorization_url(state: str, *, login_hint: str | None = None) -> str:
        settings = get_settings()
        scopes = validate_gmail_scopes(settings.gmail_scope_list)
        from urllib.parse import urlencode

        params = {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes),
            "access_type": "offline",
            "prompt": "consent select_account",
            "state": state,
            "include_granted_scopes": "false",
        }
        if login_hint:
            params["login_hint"] = login_hint
        return f"{AUTH_URI}?{urlencode(params)}"

    @staticmethod
    async def get_userinfo(access_token: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def exchange_code(code: str) -> dict[str, Any]:
        settings = get_settings()
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                TOKEN_URI,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def resolve_granted_scopes(
        access_token: str, known: list[str] | None = None
    ) -> list[str]:
        """Resolve granted scopes via tokeninfo when the token response omits them."""
        known = list(known or [])
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"access_token": access_token},
            )
            if resp.status_code >= 400:
                return known
            data = resp.json()
            scopes = [s for s in (data.get("scope") or "").split() if s]
            return scopes or known


def _header_map(payload: dict[str, Any]) -> dict[str, str]:
    headers = {}
    for h in payload.get("headers") or []:
        headers[h.get("name", "").lower()] = h.get("value", "")
    return headers


def _decode_body(data: str | None) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode()).decode("utf-8", errors="replace")


def _extract_bodies(payload: dict[str, Any]) -> tuple[str, str]:
    """Return (text, html)."""
    mime = payload.get("mimeType", "")
    body_data = (payload.get("body") or {}).get("data")
    if mime == "text/plain" and body_data:
        return _decode_body(body_data), ""
    if mime == "text/html" and body_data:
        html = _decode_body(body_data)
        return html_to_text(html), html

    text, html = "", ""
    for part in payload.get("parts") or []:
        t, h = _extract_bodies(part)
        text = text or t
        html = html or h
    return text, html


def _extract_attachments(payload: dict[str, Any]) -> list[dict[str, Any]]:
    attachments = []
    for part in payload.get("parts") or []:
        filename = part.get("filename")
        if filename:
            body = part.get("body") or {}
            attachments.append(
                {
                    "filename": filename,
                    "mime_type": part.get("mimeType"),
                    "size": body.get("size"),
                    "attachment_id": body.get("attachmentId"),
                }
            )
        if part.get("parts"):
            attachments.extend(_extract_attachments(part))
    return attachments


def normalize_gmail_message(raw: dict[str, Any]) -> dict[str, Any]:
    """Convert Gmail API message to internal email document fields."""
    payload = raw.get("payload") or {}
    headers = _header_map(payload)
    text, html = _extract_bodies(payload)
    if not text and html:
        text = html_to_text(html)
    sender = parse_address(headers.get("from"))
    to = parse_address_list(headers.get("to"))
    cc = [{"name": a["name"], "email": a["email"], "type": "cc"} for a in parse_address_list(headers.get("cc"))]
    recipients = [{"name": a["name"], "email": a["email"], "type": "to"} for a in to] + cc

    received_at = datetime.now(UTC)
    if headers.get("date"):
        try:
            received_at = parsedate_to_datetime(headers["date"])
            if received_at.tzinfo is None:
                received_at = received_at.replace(tzinfo=UTC)
        except Exception:
            internal = raw.get("internalDate")
            if internal:
                received_at = datetime.fromtimestamp(int(internal) / 1000, tz=UTC)

    msg_id = raw["id"]
    label_ids = list(raw.get("labelIds") or [])
    return {
        "provider_message_id": msg_id,
        "provider_thread_id": raw.get("threadId"),
        "sender": sender,
        "recipients": recipients,
        "subject": headers.get("subject") or "(no subject)",
        "body_text": text,
        "body_html_sanitized": sanitize_html(html) if html else None,
        "snippet": raw.get("snippet") or extract_snippet(text),
        "received_at": received_at,
        "attachments": _extract_attachments(payload),
        "headers": {
            "list-unsubscribe": headers.get("list-unsubscribe"),
            "auto-submitted": headers.get("auto-submitted"),
            "message-id": headers.get("message-id"),
        },
        "provider_web_link": f"https://mail.google.com/mail/u/0/#inbox/{msg_id}",
        "history_id": raw.get("historyId"),
        "label_ids": label_ids,
        "gmail_categories": gmail_categories_from_labels(label_ids),
    }


# Labels that must never enter the important-only pipeline
GMAIL_SKIP_LABELS = frozenset(
    {
        "SPAM",
        "TRASH",
        "CATEGORY_PROMOTIONS",
        "CATEGORY_SOCIAL",
    }
)


def gmail_categories_from_labels(label_ids: list[str] | None) -> list[str]:
    """Map Gmail labelIds to simple category names."""
    cats: list[str] = []
    for lid in label_ids or []:
        if lid.startswith("CATEGORY_"):
            cats.append(lid.removeprefix("CATEGORY_").lower())
        elif lid in {"SPAM", "TRASH", "INBOX", "IMPORTANT", "STARRED", "UNREAD"}:
            cats.append(lid.lower())
    return cats


def should_skip_gmail_labels(label_ids: list[str] | None) -> bool:
    """True when message is spam, trash, promotions, or social."""
    if not label_ids:
        return False
    return bool(GMAIL_SKIP_LABELS.intersection(label_ids))


def initial_sync_query(days: int, extras: str | None = None) -> str:
    """Gmail search for initial import.

    days=0 means from today's UTC date only. Lookback is hard-clamped to
    at most 1 day so a mis-set env cannot reintroduce month-long backfills.
    extras defaults to inbox-only minus spam/promotions/social.
    """
    from app.core.config import get_settings

    lookback = min(max(int(days), 0), 1)
    after = (datetime.now(UTC) - timedelta(days=lookback)).strftime("%Y/%m/%d")
    parts = [f"after:{after}"]
    extra = (extras if extras is not None else get_settings().email_sync_query_extras) or ""
    extra = extra.strip()
    if extra:
        parts.append(extra)
    return " ".join(parts)
