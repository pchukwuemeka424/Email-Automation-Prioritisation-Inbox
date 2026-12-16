"""
Microsoft Graph Mail.Read client.

ABSOLUTE RESTRICTION: Read-only. No send, delete, move, or flag mutation methods.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
import msal

from app.core.config import get_settings
from app.core.logging import get_logger
from app.security.readonly_guard import (
    assert_no_prohibited_methods,
    readonly_only,
    validate_microsoft_scopes,
)
from app.services.email_parser import (
    extract_snippet,
    html_to_text,
    sanitize_html,
)

logger = get_logger(__name__)

GRAPH = "https://graph.microsoft.com/v1.0"
AUTH_BASE = "https://login.microsoftonline.com"


class OutlookReadOnlyClient:
    """Read-only Microsoft Graph mail client."""

    def __init__(self, access_token: str, refresh_token: str | None = None):
        settings = get_settings()
        validate_microsoft_scopes(settings.microsoft_scope_list)
        self._access_token = access_token
        self._refresh_token = refresh_token
        self._settings = settings
        assert_no_prohibited_methods(self, context="OutlookReadOnlyClient")

    @readonly_only
    async def refresh_access_token(self) -> tuple[str, datetime | None]:
        if not self._refresh_token:
            raise ValueError("No refresh token")
        app = msal.ConfidentialClientApplication(
            self._settings.microsoft_client_id,
            authority=f"{AUTH_BASE}/{self._settings.microsoft_tenant_id}",
            client_credential=self._settings.microsoft_client_secret,
        )
        result = app.acquire_token_by_refresh_token(
            self._refresh_token,
            scopes=self._settings.microsoft_scope_list,
        )
        if "access_token" not in result:
            raise ValueError(result.get("error_description", "Token refresh failed"))
        validate_microsoft_scopes(result.get("scope", "").split() or self._settings.microsoft_scope_list)
        self._access_token = result["access_token"]
        if result.get("refresh_token"):
            self._refresh_token = result["refresh_token"]
        expires_in = result.get("expires_in", 3600)
        expiry = datetime.now(UTC) + timedelta(seconds=int(expires_in))
        return self._access_token, expiry

    @property
    def access_token(self) -> str:
        return self._access_token

    @property
    def refresh_token(self) -> str | None:
        return self._refresh_token

    async def _request(
        self, method: str, path: str, *, params: dict | None = None, json_body: dict | None = None
    ) -> dict[str, Any] | list[Any]:
        if method.upper() not in {"GET", "POST"}:
            raise PermissionError("Only GET/POST (for subscriptions/delta) allowed")
        # Block any path that looks like mutation
        forbidden_segments = (
            "/sendMail",
            "/reply",
            "/replyAll",
            "/forward",
            "/move",
            "/createReply",
            "/createForward",
        )
        lower = path.lower()
        for seg in forbidden_segments:
            if seg.lower() in lower:
                raise PermissionError(f"Prohibited Graph path: {path}")

        headers = {"Authorization": f"Bearer {self._access_token}"}
        url = path if path.startswith("http") else f"{GRAPH}{path}"
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.request(method, url, headers=headers, params=params, json=json_body)
            if resp.status_code == 401 and self._refresh_token:
                await self.refresh_access_token()
                headers["Authorization"] = f"Bearer {self._access_token}"
                resp = await client.request(method, url, headers=headers, params=params, json=json_body)
            resp.raise_for_status()
            if resp.status_code == 204:
                return {}
            return resp.json()

    @readonly_only
    async def get_profile(self) -> dict[str, Any]:
        return await self._request("GET", "/me")  # type: ignore[return-value]

    @readonly_only
    async def list_messages(
        self,
        *,
        top: int = 50,
        skip: int = 0,
        filter_query: str | None = None,
        delta_link: str | None = None,
    ) -> dict[str, Any]:
        if delta_link:
            return await self._request("GET", delta_link)  # type: ignore[return-value]
        params: dict[str, Any] = {
            "$top": top,
            "$skip": skip,
            "$orderby": "receivedDateTime desc",
            "$select": (
                "id,conversationId,subject,bodyPreview,body,from,toRecipients,"
                "ccRecipients,receivedDateTime,hasAttachments,webLink,internetMessageId"
            ),
        }
        if filter_query:
            params["$filter"] = filter_query
        return await self._request("GET", "/me/mailFolders/inbox/messages", params=params)  # type: ignore[return-value]

    @readonly_only
    async def list_attachments(self, message_id: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"/me/messages/{message_id}/attachments",
            params={"$select": "id,name,contentType,size,isInline"},
        )  # type: ignore[return-value]

    @readonly_only
    async def get_message(self, message_id: str) -> dict[str, Any]:
        params = {
            "$select": (
                "id,conversationId,subject,bodyPreview,body,from,toRecipients,"
                "ccRecipients,receivedDateTime,hasAttachments,webLink,internetMessageId"
            )
        }
        return await self._request("GET", f"/me/messages/{message_id}", params=params)  # type: ignore[return-value]

    @readonly_only
    async def delta_messages(self, delta_link: str | None = None) -> dict[str, Any]:
        if delta_link:
            return await self._request("GET", delta_link)  # type: ignore[return-value]
        return await self._request(
            "GET",
            "/me/mailFolders/inbox/messages/delta",
            params={
                "$select": "id,conversationId,subject,bodyPreview,from,receivedDateTime,webLink"
            },
        )  # type: ignore[return-value]

    @readonly_only
    async def create_subscription(
        self, notification_url: str, client_state: str, expiration_hours: int = 48
    ) -> dict[str, Any]:
        expiration = datetime.now(UTC) + timedelta(hours=expiration_hours)
        body = {
            "changeType": "created",
            "notificationUrl": notification_url,
            "resource": "me/mailFolders('inbox')/messages",
            "expirationDateTime": expiration.strftime("%Y-%m-%dT%H:%M:%S.0000000Z"),
            "clientState": client_state,
        }
        return await self._request("POST", "/subscriptions", json_body=body)  # type: ignore[return-value]

    @staticmethod
    def build_authorization_url(state: str) -> str:
        settings = get_settings()
        scopes = validate_microsoft_scopes(settings.microsoft_scope_list)
        params = {
            "client_id": settings.microsoft_client_id,
            "response_type": "code",
            "redirect_uri": settings.microsoft_redirect_uri,
            "response_mode": "query",
            "scope": " ".join(scopes),
            "state": state,
        }
        return f"{AUTH_BASE}/{settings.microsoft_tenant_id}/oauth2/v2.0/authorize?{urlencode(params)}"

    @staticmethod
    async def exchange_code(code: str) -> dict[str, Any]:
        settings = get_settings()
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{AUTH_BASE}/{settings.microsoft_tenant_id}/oauth2/v2.0/token",
                data={
                    "client_id": settings.microsoft_client_id,
                    "client_secret": settings.microsoft_client_secret,
                    "code": code,
                    "redirect_uri": settings.microsoft_redirect_uri,
                    "grant_type": "authorization_code",
                    "scope": " ".join(settings.microsoft_scope_list),
                },
            )
            resp.raise_for_status()
            data = resp.json()
            validate_microsoft_scopes(data.get("scope", "").split() or settings.microsoft_scope_list)
            return data


def should_skip_outlook_message(raw: dict[str, Any] | None = None, *, categories: list[str] | None = None, inference: str | None = None) -> bool:
    """Skip junk/clutter/other-focused mail when promotions filtering is on."""
    if raw is not None:
        inference = (raw.get("inferenceClassification") or "").lower()
        categories = [str(c).lower() for c in (raw.get("categories") or [])]
    cats = set(categories or [])
    if inference == "other":
        return True
    junk_markers = {"junk", "clutter", "promotions", "newsletter"}
    return bool(cats.intersection(junk_markers))


def normalize_outlook_message(raw: dict[str, Any]) -> dict[str, Any]:
    from_info = (raw.get("from") or {}).get("emailAddress") or {}
    sender = {
        "name": from_info.get("name"),
        "email": (from_info.get("address") or "").lower(),
    }
    recipients = []
    for r in raw.get("toRecipients") or []:
        ea = r.get("emailAddress") or {}
        recipients.append({"name": ea.get("name"), "email": (ea.get("address") or "").lower(), "type": "to"})
    for r in raw.get("ccRecipients") or []:
        ea = r.get("emailAddress") or {}
        recipients.append({"name": ea.get("name"), "email": (ea.get("address") or "").lower(), "type": "cc"})

    body = raw.get("body") or {}
    content = body.get("content") or ""
    content_type = (body.get("contentType") or "text").lower()
    if content_type == "html":
        html = content
        text = html_to_text(html)
        sanitized = sanitize_html(html)
    else:
        text = content
        sanitized = None

    received = raw.get("receivedDateTime")
    if received:
        received_at = datetime.fromisoformat(received.replace("Z", "+00:00"))
    else:
        received_at = datetime.now(UTC)

    inference = (raw.get("inferenceClassification") or "").lower()
    categories = [str(c).lower() for c in (raw.get("categories") or [])]
    # Treat focused/other clutter and junk-like categories as skip signals
    if inference == "other":
        categories.append("clutter")
    return {
        "provider_message_id": raw["id"],
        "provider_thread_id": raw.get("conversationId"),
        "sender": sender,
        "recipients": recipients,
        "subject": raw.get("subject") or "(no subject)",
        "body_text": text,
        "body_html_sanitized": sanitized,
        "snippet": raw.get("bodyPreview") or extract_snippet(text),
        "received_at": received_at,
        "attachments": raw.get("attachments_normalized") or [],
        "headers": {
            "message-id": raw.get("internetMessageId"),
        },
        "provider_web_link": raw.get("webLink"),
        "has_attachments": bool(raw.get("hasAttachments")),
        "label_ids": [],
        "gmail_categories": categories,
        "outlook_inference": inference or None,
    }


def initial_sync_filter(days: int) -> str:
    """Outlook filter for initial import. Lookback clamped to 0–30 days."""
    lookback = min(max(int(days), 0), 30)
    after = (datetime.now(UTC) - timedelta(days=lookback)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    return f"receivedDateTime ge {after}"
