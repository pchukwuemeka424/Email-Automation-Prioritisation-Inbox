"""Health and readiness probes."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import get_db
from app.security.readonly_guard import ALLOWED_GMAIL_SCOPES, FORBIDDEN_SCOPES

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    return {"status": "ok", "service": "inbox-sentinel-ai"}


@router.get("/ready")
async def ready():
    try:
        db = get_db()
        await db.command("ping")
        return {"status": "ready", "mongodb": "ok"}
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "error": str(exc)},
        )


@router.get("/security/readonly-invariants")
async def readonly_invariants():
    """Expose security invariants for monitoring and acceptance tests."""
    settings = get_settings()
    return {
        "gmail_scopes": settings.gmail_scope_list,
        "microsoft_scopes": settings.microsoft_scope_list,
        "allowed_gmail_scopes": sorted(ALLOWED_GMAIL_SCOPES),
        "forbidden_scopes_blocked": sorted(FORBIDDEN_SCOPES),
        "email_mutation_endpoints": [],
        "guarantees": [
            "no_send",
            "no_delete",
            "no_archive",
            "no_mark_as_read",
            "no_draft",
            "no_label_modify",
            "action_completion_app_db_only",
        ],
    }
