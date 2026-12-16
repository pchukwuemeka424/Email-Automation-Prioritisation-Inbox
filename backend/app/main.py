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
)
from app.api.routes import settings as settings_routes
from app.core.config import get_settings
from app.core.database import close_db, connect_db
from app.core.logging import get_logger, setup_logging
from app.models.indexes import ensure_indexes
from app.services.processing_pipeline import backfill_intelligence

logger = get_logger(__name__)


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

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        logger.exception("unhandled_error", path=str(request.url.path))
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app


app = create_app()
