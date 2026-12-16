"""Authentication routes."""

from datetime import UTC, datetime

from bson import ObjectId
from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, Database, audit_log
from app.core.config import get_settings
from app.core.security import generate_mfa_secret
from app.core.totp import provisioning_uri, verify_totp
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    MfaCodeRequest,
    MfaSetupResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    SessionResponse,
    TokenResponse,
    UserResponse,
)
from app.services import auth_service
from app.services.access import resolve_access
from app.services.reset_delivery import deliver_password_reset

router = APIRouter(prefix="/auth", tags=["auth"])


async def _user_response(db, user) -> UserResponse:
    scope = await resolve_access(db, user)
    access = {
        "workspace_id": str(scope.workspace["_id"]) if scope.workspace else None,
        "workspace_role": scope.workspace_role,
        "share_full_body": bool((scope.workspace or {}).get("share_full_body", True))
        if scope.workspace
        else True,
        "can_view_body": scope.can_view_body,
    }
    return UserResponse(**auth_service.user_to_response(user, access))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, db: Database):
    try:
        user = await auth_service.register_user(db, data)
        tokens = await auth_service.issue_tokens(db, user)
        await audit_log(db, user_id=str(user["_id"]), operation="register", resource="user", outcome="success")
        return tokens
    except auth_service.AuthError as exc:
        raise HTTPException(exc.status_code, detail=exc.message) from exc


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: Database):
    try:
        user = await auth_service.authenticate(db, data.email, data.password, data.mfa_code)
        tokens = await auth_service.issue_tokens(db, user)
        await audit_log(db, user_id=str(user["_id"]), operation="login", resource="user", outcome="success")
        return tokens
    except auth_service.AuthError as exc:
        await audit_log(db, user_id=None, operation="login", resource="user", outcome="failure")
        raise HTTPException(exc.status_code, detail=exc.message) from exc


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshRequest, db: Database):
    try:
        return await auth_service.rotate_refresh_token(db, data.refresh_token)
    except auth_service.AuthError as exc:
        raise HTTPException(exc.status_code, detail=exc.message) from exc


@router.post("/logout", response_model=MessageResponse)
async def logout(data: RefreshRequest, db: Database, user: CurrentUser):
    await auth_service.logout(db, data.refresh_token)
    await audit_log(db, user_id=str(user["_id"]), operation="logout", resource="user", outcome="success")
    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserResponse)
async def me(user: CurrentUser, db: Database):
    return await _user_response(db, user)


@router.post("/password-reset/request", response_model=MessageResponse)
async def password_reset_request(data: PasswordResetRequest, db: Database):
    token = await auth_service.request_password_reset(db, data.email)
    debug_url = None
    if token:
        settings = get_settings()
        reset_url = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
        delivered = await deliver_password_reset(to_email=data.email.lower(), reset_url=reset_url)
        debug_url = delivered.get("debug_reset_url")
        await audit_log(
            db,
            user_id=None,
            operation="password_reset_request",
            resource="user",
            outcome="success",
            metadata={"email": data.email.lower(), "smtp_sent": delivered.get("smtp_sent")},
        )
    return MessageResponse(
        message="If the email exists, a reset link has been sent",
        debug_reset_url=debug_url if isinstance(debug_url, str) else None,
    )


@router.post("/password-reset/confirm", response_model=MessageResponse)
async def password_reset_confirm(data: PasswordResetConfirm, db: Database):
    try:
        await auth_service.confirm_password_reset(db, data.token, data.new_password)
        return MessageResponse(message="Password updated")
    except auth_service.AuthError as exc:
        raise HTTPException(exc.status_code, detail=exc.message) from exc


@router.post("/mfa/setup", response_model=MfaSetupResponse)
async def mfa_setup(user: CurrentUser, db: Database):
    secret = generate_mfa_secret()
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"mfa_pending_secret": secret, "updated_at": datetime.now(UTC)}},
    )
    return MfaSetupResponse(
        secret=secret,
        otpauth_url=provisioning_uri(secret, email=user["email"]),
    )


@router.post("/mfa/enable", response_model=UserResponse)
async def mfa_enable(data: MfaCodeRequest, user: CurrentUser, db: Database):
    secret = user.get("mfa_pending_secret") or user.get("mfa_secret")
    if not secret or not verify_totp(secret, data.code):
        raise HTTPException(400, detail="Invalid MFA code")
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "mfa_enabled": True,
                "mfa_secret": secret,
                "updated_at": datetime.now(UTC),
            },
            "$unset": {"mfa_pending_secret": ""},
        },
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    await audit_log(db, user_id=str(user["_id"]), operation="mfa_enable", resource="user", outcome="success")
    return await _user_response(db, refreshed or user)


@router.post("/mfa/disable", response_model=UserResponse)
async def mfa_disable(data: MfaCodeRequest, user: CurrentUser, db: Database):
    if not user.get("mfa_enabled") or not verify_totp(user.get("mfa_secret") or "", data.code):
        raise HTTPException(400, detail="Invalid MFA code")
    await db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {"mfa_enabled": False, "updated_at": datetime.now(UTC)},
            "$unset": {"mfa_secret": "", "mfa_pending_secret": ""},
        },
    )
    refreshed = await db.users.find_one({"_id": user["_id"]})
    await audit_log(db, user_id=str(user["_id"]), operation="mfa_disable", resource="user", outcome="success")
    return await _user_response(db, refreshed or user)


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(user: CurrentUser, db: Database):
    items = []
    async for row in db.refresh_tokens.find(
        {"user_id": user["_id"], "revoked": False}
    ).sort("created_at", -1).limit(50):
        items.append(
            SessionResponse(
                jti=row["jti"],
                created_at=row.get("created_at"),
                expires_at=row.get("expires_at"),
                current=False,
            )
        )
    return items


@router.delete("/sessions/{jti}", response_model=MessageResponse)
async def revoke_session(jti: str, user: CurrentUser, db: Database):
    result = await db.refresh_tokens.update_one(
        {"jti": jti, "user_id": user["_id"]},
        {"$set": {"revoked": True}},
    )
    if not result.matched_count:
        raise HTTPException(404, detail="Session not found")
    await audit_log(
        db,
        user_id=str(user["_id"]),
        operation="session_revoke",
        resource="session",
        outcome="success",
        metadata={"jti": jti},
    )
    return MessageResponse(message="Session revoked")
