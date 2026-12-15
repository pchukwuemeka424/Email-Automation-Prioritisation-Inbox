"""Authentication routes."""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, Database, audit_log
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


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
async def me(user: CurrentUser):
    return UserResponse(**auth_service.user_to_response(user))


@router.post("/password-reset/request", response_model=MessageResponse)
async def password_reset_request(data: PasswordResetRequest, db: Database):
    token = await auth_service.request_password_reset(db, data.email)
    # In production, email the token via a transactional email provider.
    # We never send via the user's connected mailbox APIs.
    if token:
        await audit_log(
            db,
            user_id=None,
            operation="password_reset_request",
            resource="user",
            outcome="success",
            metadata={"email": data.email.lower()},
        )
    return MessageResponse(message="If the email exists, a reset link has been sent")


@router.post("/password-reset/confirm", response_model=MessageResponse)
async def password_reset_confirm(data: PasswordResetConfirm, db: Database):
    try:
        await auth_service.confirm_password_reset(db, data.token, data.new_password)
        return MessageResponse(message="Password updated")
    except auth_service.AuthError as exc:
        raise HTTPException(exc.status_code, detail=exc.message) from exc
