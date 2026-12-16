"""INBOX SENTINEL AI — FastAPI application entrypoint."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.routes import (
    actions,
    auth,
    dashboard,
    emails,
    health,
    notifications,
    oauth,
    telegram,
    whatsapp,
    workspace,
)
from app.api.routes import settings as settings_routes
from app.core.config import get_settings
from app.core.database import close_db, connect_db
from app.core.logging import get_logger, setup_logging
from app.models.indexes import ensure_indexes
from app.services.processing_pipeline import backfill_intelligence

logger = get_logger(__name__)


async def _encrypt_legacy_email_fields(db) -> None:
    """Encrypt plaintext bodies/summaries already stored before the trust pack."""
    from app.core.field_crypto import EMAIL_SECRET_FIELDS, encrypt_field

    try:
        cursor = db.emails.find({}, {field: 1 for field in EMAIL_SECRET_FIELDS})
        updated = 0
        async for doc in cursor:
            sets = {}
            for field in EMAIL_SECRET_FIELDS:
                value = doc.get(field)
                if isinstance(value, str) and value and not value.startswith("enc:v1:"):
                    sets[field] = encrypt_field(value)
            if sets:
                await db.emails.update_one({"_id": doc["_id"]}, {"$set": sets})
                updated += 1
        if updated:
            logger.info("legacy_email_fields_encrypted", count=updated)
    except Exception:
        logger.exception("legacy_email_encrypt_failed")


async def _run_intelligence_backfill(db) -> None:
    """Populate actions, deadlines, and in-app alerts for already-processed mail."""
    try:
        for _ in range(20):
            result = await backfill_intelligence(db, limit=40)
            if not result.get("remaining"):
                break
            await asyncio.sleep(0.2)
    except Exception:
        logger.exception("intelligence_backfill_startup_failed")


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.endswith("/health") or path.endswith("/health/ready") or request.method == "OPTIONS":
            return await call_next(request)
        cfg = get_settings()
        limit = max(1, int(cfg.rate_limit_per_minute or 120))
        ident = request.headers.get("authorization") or (request.client.host if request.client else "anon")
        key = f"rl:{ident[-48:]}:{path.split('?')[0]}"
        try:
            import redis.asyncio as redis

            client = redis.from_url(cfg.redis_url, decode_responses=True)
            count = await client.incr(key)
            if count == 1:
                await client.expire(key, 60)
            await client.aclose()
            if count > limit:
                return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
        except Exception:
            logger.warning("rate_limit_unavailable")
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["X-XSS-Protection"] = "0"
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    setup_logging(cfg.debug)
    db = await connect_db()
    await ensure_indexes(db)
    asyncio.create_task(_encrypt_legacy_email_fields(db))
    asyncio.create_task(_run_intelligence_backfill(db))
    logger.info("app_started", env=cfg.app_env)
    yield
    await close_db()
    logger.info("app_stopped")


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title=cfg.app_name,
        description=(
            "Read-only email intelligence platform. "
            "Never sends, replies, deletes, archives, or modifies emails."
        ),
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware)

    prefix = cfg.api_prefix
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(oauth.router, prefix=prefix)
    app.include_router(emails.router, prefix=prefix)
    app.include_router(actions.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(settings_routes.router, prefix=prefix)
    app.include_router(telegram.router, prefix=prefix)
    app.include_router(whatsapp.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(workspace.router, prefix=prefix)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        logger.exception("unhandled_error", path=str(request.url.path))
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app


app = create_app()
