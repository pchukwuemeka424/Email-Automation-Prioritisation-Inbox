"""MongoDB index definitions and migration helper."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import get_logger

logger = get_logger(__name__)


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create production indexes. Idempotent."""

    # users
    await db.users.create_index("email", unique=True)
    await db.users.create_index("telegram.chat_id", sparse=True)
    await db.users.create_index("telegram.link_code", sparse=True, unique=True)
    await db.users.create_index("whatsapp.phone", sparse=True)
    await db.users.create_index("whatsapp.link_code", sparse=True, unique=True)

    # refresh_tokens
    await db.refresh_tokens.create_index("jti", unique=True)
    await db.refresh_tokens.create_index([("user_id", 1), ("family", 1)])
    await db.refresh_tokens.create_index("expires_at", expireAfterSeconds=0)

    # oauth_states (short-lived)
    await db.oauth_states.create_index("state", unique=True)
    await db.oauth_states.create_index("expires_at", expireAfterSeconds=0)

    # Google login one-time codes
    await db.oauth_login_codes.create_index("code", unique=True)
    await db.oauth_login_codes.create_index("expires_at", expireAfterSeconds=0)

    # email_accounts
    await db.email_accounts.create_index(
        [("user_id", 1), ("provider", 1), ("provider_account_id", 1)],
        unique=True,
    )
    await db.email_accounts.create_index([("user_id", 1), ("sync_status", 1)])

    # emails — tenant isolation + provider uniqueness
    await db.emails.create_index(
        [("account_id", 1), ("provider_message_id", 1)],
        unique=True,
    )
    await db.emails.create_index([("user_id", 1), ("received_at", -1)])
    await db.emails.create_index([("user_id", 1), ("classification", 1), ("received_at", -1)])
    await db.emails.create_index([("user_id", 1), ("priority_score", -1)])
    await db.emails.create_index([("user_id", 1), ("requires_action", 1)])
    await db.emails.create_index([("user_id", 1), ("provider_thread_id", 1)])
    await db.emails.create_index([("user_id", 1), ("processing_status", 1)])
    await db.emails.create_index([("account_id", 1), ("provider_thread_id", 1)])

    # conversations
    await db.conversations.create_index(
        [("account_id", 1), ("provider_thread_id", 1)],
        unique=True,
    )
    await db.conversations.create_index([("user_id", 1), ("status", 1), ("latest_activity", -1)])
    await db.conversations.create_index([("user_id", 1), ("priority", -1)])

    # actions — NO TTL on unresolved actions
    await db.actions.create_index([("user_id", 1), ("status", 1), ("deadline", 1)])
    await db.actions.create_index([("user_id", 1), ("conversation_id", 1), ("status", 1)])
    await db.actions.create_index([("email_id", 1)])
    await db.actions.create_index(
        [("user_id", 1), ("deduplication_key", 1)],
        unique=True,
        sparse=True,
    )

    # notifications
    await db.notifications.create_index(
        [("user_id", 1), ("deduplication_key", 1)],
        unique=True,
    )
    await db.notifications.create_index(
        [("delivery_status", 1), ("scheduled_at", 1)]
    )
    await db.notifications.create_index([("user_id", 1), ("created_at", -1)])

    # ai_processing_logs — TTL 90 days
    await db.ai_processing_logs.create_index([("user_id", 1), ("email_id", 1)])
    await db.ai_processing_logs.create_index(
        "created_at", expireAfterSeconds=90 * 24 * 3600
    )

    # audit_logs — TTL 365 days
    await db.audit_logs.create_index([("user_id", 1), ("timestamp", -1)])
    await db.audit_logs.create_index("timestamp", expireAfterSeconds=365 * 24 * 3600)

    # password_reset_tokens
    await db.password_reset_tokens.create_index("token_hash", unique=True)
    await db.password_reset_tokens.create_index("expires_at", expireAfterSeconds=0)

    logger.info("mongodb_indexes_ensured")
