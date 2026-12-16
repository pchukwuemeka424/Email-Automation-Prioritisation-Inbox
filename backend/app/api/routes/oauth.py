"""OAuth routes for Gmail and Outlook — read-only scopes only."""

from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, Database, audit_log
from app.services.access import require_mailbox_owner, resolve_access
from app.core.config import get_settings
from app.core.security import encrypt_token, generate_oauth_state
from app.integrations.gmail_client import GmailReadOnlyClient
from app.integrations.outlook_client import OutlookReadOnlyClient
from app.models.enums import EmailProvider, SyncStatus
from app.schemas.accounts import EmailAccountResponse, OAuthStartResponse
from app.schemas.auth import TokenResponse
from app.security.readonly_guard import (
    ReadOnlyViolationError,
    validate_gmail_scopes,
    validate_microsoft_scopes,
)
from app.services.google_auth_service import (
    MailboxOwnedError,
    create_login_exchange_code,
    exchange_login_code,
    get_or_create_google_user,
    upsert_gmail_account,
)
from app.workers.tasks import sync_email_account

router = APIRouter(prefix="/oauth", tags=["oauth"])


class GoogleExchangeRequest(BaseModel):
    code: str = Field(min_length=10)


class GoogleStatusResponse(BaseModel):
    configured: bool
    redirect_uri: str
    scopes: list[str]


async def _store_state(
    db,
    *,
    provider: str,
    flow: str,
    user_id: str | None = None,
) -> str:
    state = generate_oauth_state()
    await db.oauth_states.insert_one(
        {
            "state": state,
            "user_id": ObjectId(user_id) if user_id else None,
            "provider": provider,
            "flow": flow,  # "connect" | "login"
            "expires_at": datetime.now(UTC) + timedelta(minutes=10),
            "created_at": datetime.now(UTC),
        }
    )
    return state


def _require_google_configured() -> Any:
    settings = get_settings()
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(
            400,
            detail=(
                "Google OAuth not configured. Set GOOGLE_CLIENT_ID and "
                "GOOGLE_CLIENT_SECRET in .env, then restart the backend."
            ),
        )
    return settings


@router.get("/google/status", response_model=GoogleStatusResponse)
async def google_status():
    settings = get_settings()
    return GoogleStatusResponse(
        configured=bool(settings.google_client_id and settings.google_client_secret),
        redirect_uri=settings.google_redirect_uri,
        scopes=settings.gmail_scope_list,
    )


@router.get("/google/login/start", response_model=OAuthStartResponse)
async def google_login_start(db: Database):
    """Public: Sign in with Google and connect Gmail (read-only) in one step."""
    settings = _require_google_configured()
    validate_gmail_scopes(settings.gmail_scope_list)
    state = await _store_state(db, provider="gmail", flow="login")
    url = GmailReadOnlyClient.build_authorization_url(state)
    return OAuthStartResponse(authorization_url=url, state=state)


@router.post("/google/exchange", response_model=TokenResponse)
async def google_exchange(data: GoogleExchangeRequest, db: Database):
    """Exchange one-time Google login code for JWT session tokens."""
    try:
        tokens = await exchange_login_code(db, data.code)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return TokenResponse(**tokens)


@router.get("/gmail/start", response_model=OAuthStartResponse)
async def gmail_start(user: CurrentUser, db: Database):
    """Authenticated: connect an additional Gmail mailbox."""
    require_mailbox_owner(await resolve_access(db, user))
    settings = _require_google_configured()
    validate_gmail_scopes(settings.gmail_scope_list)
    state = await _store_state(
        db, provider="gmail", flow="connect", user_id=str(user["_id"])
    )
    # No login_hint: let the user pick any Google account (their own mailbox).
    url = GmailReadOnlyClient.build_authorization_url(state)
    return OAuthStartResponse(authorization_url=url, state=state)


def _oauth_error_redirect(frontend_url: str, message: str, *, flow: str = "login") -> RedirectResponse:
    from urllib.parse import quote

    path = "/login" if flow == "login" else "/dashboard/accounts"
    return RedirectResponse(f"{frontend_url}{path}?error={quote(message)}")


@router.get("/gmail/callback")
async def gmail_callback(
    db: Database,
    code: str = Query(...),
    state: str = Query(...),
    error: str | None = Query(None),
):
    settings = get_settings()
    if error:
        return _oauth_error_redirect(settings.frontend_url, error)

    stored = await db.oauth_states.find_one({"state": state, "provider": "gmail"})
    if not stored:
        return _oauth_error_redirect(settings.frontend_url, "Invalid OAuth state")
    await db.oauth_states.delete_one({"_id": stored["_id"]})
    flow = stored.get("flow") or "connect"

    try:
        token_data = await GmailReadOnlyClient.exchange_code(code)
        access = token_data["access_token"]
        refresh = token_data.get("refresh_token")
        scopes = [s for s in (token_data.get("scope") or "").split() if s]
        if not any("gmail.readonly" in s for s in scopes):
            # Token response sometimes omits scopes; resolve via tokeninfo.
            scopes = await GmailReadOnlyClient.resolve_granted_scopes(access, scopes)
        granted = scopes if scopes else settings.gmail_scope_list
        validate_gmail_scopes(granted)

        client = GmailReadOnlyClient(access, refresh)
        profile = await client.get_profile()
        email_address = (profile.get("emailAddress") or "").lower()
        if not email_address:
            raise ValueError("Could not read Gmail profile email")

        display_name = email_address
        try:
            info = await GmailReadOnlyClient.get_userinfo(access)
            display_name = info.get("name") or email_address
            email_address = (info.get("email") or email_address).lower()
        except Exception:
            pass

        expires_in = int(token_data.get("expires_in", 3600))
    except ReadOnlyViolationError:
        return _oauth_error_redirect(
            settings.frontend_url,
            "Gmail read-only access was not granted. Approve Gmail access on the consent screen.",
            flow=flow,
        )
    except Exception as exc:
        return _oauth_error_redirect(
            settings.frontend_url,
            f"Google sign-in failed: {exc}",
            flow=flow,
        )

    if flow == "login":
        try:
            user = await get_or_create_google_user(
                db, email=email_address, full_name=display_name
            )
            account_id = await upsert_gmail_account(
                db,
                user_id=user["_id"],
                email_address=email_address,
                access_token=access,
                refresh_token=refresh,
                expires_in=expires_in,
                scopes=granted,
                display_name=display_name,
            )
        except MailboxOwnedError as exc:
            return _oauth_error_redirect(settings.frontend_url, str(exc), flow="login")
        except ValueError as exc:
            return _oauth_error_redirect(settings.frontend_url, str(exc), flow="login")
        await audit_log(
            db,
            user_id=str(user["_id"]),
            operation="google_login_connect",
            resource="email_account",
            outcome="success",
            metadata={"provider": "gmail", "email": email_address},
        )
        sync_email_account.delay(str(account_id))
        login_code = await create_login_exchange_code(db, user)
        return RedirectResponse(
            f"{settings.frontend_url}/auth/google/callback?code={login_code}"
        )

    # Authenticated connect flow — mailbox tokens belong to this user only
    user_id = stored.get("user_id")
    if not user_id:
        return _oauth_error_redirect(
            settings.frontend_url, "Missing user for Gmail connect", flow="connect"
        )

    try:
        account_id = await upsert_gmail_account(
            db,
            user_id=user_id,
            email_address=email_address,
            access_token=access,
            refresh_token=refresh,
            expires_in=expires_in,
            scopes=granted,
            display_name=display_name,
        )
    except MailboxOwnedError as exc:
        return _oauth_error_redirect(settings.frontend_url, str(exc), flow="connect")
    await audit_log(
        db,
        user_id=str(user_id),
        operation="oauth_connect",
        resource="email_account",
        outcome="success",
        metadata={"provider": "gmail", "email": email_address},
    )
    sync_email_account.delay(str(account_id))
    return RedirectResponse(
        f"{settings.frontend_url}/dashboard/accounts?connected=gmail"
    )


@router.get("/outlook/start", response_model=OAuthStartResponse)
async def outlook_start(user: CurrentUser, db: Database):
    require_mailbox_owner(await resolve_access(db, user))
    settings = get_settings()
    if not settings.microsoft_client_id or not settings.microsoft_client_secret:
        raise HTTPException(400, detail="Outlook OAuth not configured")
    validate_microsoft_scopes(settings.microsoft_scope_list)
    state = await _store_state(
        db, provider="outlook", flow="connect", user_id=str(user["_id"])
    )
    url = OutlookReadOnlyClient.build_authorization_url(state)
    return OAuthStartResponse(authorization_url=url, state=state)


@router.get("/outlook/callback")
async def outlook_callback(
    db: Database,
    code: str = Query(...),
    state: str = Query(...),
    error: str | None = Query(None),
):
    settings = get_settings()
    if error:
        return RedirectResponse(f"{settings.frontend_url}/dashboard/accounts?error={error}")

    stored = await db.oauth_states.find_one({"state": state, "provider": "outlook"})
    if not stored:
        raise HTTPException(400, detail="Invalid OAuth state")
    await db.oauth_states.delete_one({"_id": stored["_id"]})

    token_data = await OutlookReadOnlyClient.exchange_code(code)
    access = token_data["access_token"]
    refresh = token_data.get("refresh_token")
    scopes = (token_data.get("scope") or "").split()
    validate_microsoft_scopes(scopes or settings.microsoft_scope_list)

    client = OutlookReadOnlyClient(access, refresh)
    profile = await client.get_profile()
    email_address = (profile.get("mail") or profile.get("userPrincipalName") or "").lower()
    expires_in = int(token_data.get("expires_in", 3600))

    now = datetime.now(UTC)
    user_id = stored.get("user_id")
    if isinstance(user_id, str) and ObjectId.is_valid(user_id):
        user_id = ObjectId(user_id)
    provider_account_id = profile.get("id") or email_address
    foreign = await db.email_accounts.find_one(
        {
            "provider": EmailProvider.OUTLOOK.value,
            "provider_account_id": provider_account_id,
            "user_id": {"$ne": user_id},
        }
    )
    if foreign:
        from urllib.parse import quote

        return RedirectResponse(
            f"{settings.frontend_url}/dashboard/accounts?error="
            + quote(
                "This Outlook mailbox is already connected to another Inbox Sentinel account."
            )
        )
    doc = {
        "user_id": user_id,
        "provider": EmailProvider.OUTLOOK.value,
        "provider_account_id": provider_account_id,
        "email_address": email_address,
        "display_name": profile.get("displayName"),
        "encrypted_access_token": encrypt_token(access),
        "token_expiry": now + timedelta(seconds=expires_in),
        "granted_scopes": scopes or settings.microsoft_scope_list,
        "sync_status": SyncStatus.PENDING.value,
        "error_message": None,
        "updated_at": now,
    }
    if refresh:
        doc["encrypted_refresh_token"] = encrypt_token(refresh)

    existing = await db.email_accounts.find_one(
        {
            "user_id": user_id,
            "provider": EmailProvider.OUTLOOK.value,
            "provider_account_id": doc["provider_account_id"],
        }
    )
    if existing:
        # Preserve refresh token + sync cursor unless we got a new refresh token
        updates = {**doc}
        if not refresh:
            updates.pop("encrypted_refresh_token", None)
        await db.email_accounts.update_one(
            {"_id": existing["_id"]},
            {"$set": updates},
        )
        account_id = existing["_id"]
    else:
        doc.update(
            {
                "encrypted_refresh_token": encrypt_token(refresh) if refresh else None,
                "sync_cursor": {},
                "initial_sync_done": False,
                "last_synced_at": None,
                "created_at": now,
            }
        )
        result = await db.email_accounts.insert_one(doc)
        account_id = result.inserted_id

    await audit_log(
        db,
        user_id=str(stored["user_id"]),
        operation="oauth_connect",
        resource="email_account",
        outcome="success",
        metadata={"provider": "outlook", "email": email_address},
    )
    sync_email_account.delay(str(account_id))
    return RedirectResponse(f"{settings.frontend_url}/dashboard/accounts?connected=outlook")


@router.get("/accounts", response_model=list[EmailAccountResponse])
async def list_accounts(user: CurrentUser, db: Database):
    scope = await resolve_access(db, user)
    accounts = await db.email_accounts.find({"user_id": scope.owner_id}).to_list(50)
    return [
        EmailAccountResponse(
            id=str(a["_id"]),
            provider=a["provider"],
            email_address=a.get("email_address") or a.get("provider_account_id"),
            display_name=a.get("display_name"),
            sync_status=a.get("sync_status", SyncStatus.IDLE),
            last_synced_at=a.get("last_synced_at"),
            granted_scopes=a.get("granted_scopes") or [],
            created_at=a["created_at"],
            error_message=a.get("error_message"),
        )
        for a in accounts
    ]


@router.delete("/accounts/{account_id}")
async def disconnect_account(account_id: str, user: CurrentUser, db: Database):
    require_mailbox_owner(await resolve_access(db, user))
    if not ObjectId.is_valid(account_id):
        raise HTTPException(400, detail="Invalid account id")
    oid = ObjectId(account_id)
    account = await db.email_accounts.find_one({"_id": oid, "user_id": user["_id"]})
    if not account:
        raise HTTPException(404, detail="Account not found")

    email_docs = await db.emails.find(
        {"user_id": user["_id"], "account_id": oid}, {"_id": 1}
    ).to_list(5000)
    email_ids = [d["_id"] for d in email_docs]
    email_id_strs = [str(i) for i in email_ids]
    actions = await db.actions.find(
        {
            "user_id": user["_id"],
            "$or": [
                {"email_id": {"$in": email_ids}},
                {"email_id": {"$in": email_id_strs}},
            ],
        },
        {"_id": 1},
    ).to_list(5000)
    action_ids = [a["_id"] for a in actions]
    if action_ids:
        await db.notifications.delete_many(
            {"user_id": user["_id"], "action_id": {"$in": action_ids}}
        )
    if email_ids:
        await db.notifications.delete_many(
            {"user_id": user["_id"], "email_id": {"$in": email_ids}}
        )
        await db.actions.delete_many(
            {
                "user_id": user["_id"],
                "$or": [
                    {"email_id": {"$in": email_ids}},
                    {"email_id": {"$in": email_id_strs}},
                ],
            }
        )
        await db.emails.delete_many({"user_id": user["_id"], "account_id": oid})
    await db.conversations.delete_many({"user_id": user["_id"], "account_id": oid})
    await db.email_accounts.delete_one({"_id": oid, "user_id": user["_id"]})
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="oauth_disconnect",
        resource="email_account",
        outcome="success",
        metadata={
            "account_id": account_id,
            "emails_removed": len(email_ids),
            "actions_removed": len(action_ids),
        },
    )
    return {
        "message": "Account disconnected",
        "emails_removed": len(email_ids),
        "actions_removed": len(action_ids),
    }


@router.post("/accounts/{account_id}/sync")
async def trigger_sync(account_id: str, user: CurrentUser, db: Database):
    require_mailbox_owner(await resolve_access(db, user))
    if not ObjectId.is_valid(account_id):
        raise HTTPException(400, detail="Invalid account id")
    account = await db.email_accounts.find_one(
        {"_id": ObjectId(account_id), "user_id": user["_id"]}
    )
    if not account:
        raise HTTPException(404, detail="Account not found")
    sync_email_account.delay(account_id)
    return {"message": "Sync queued"}
