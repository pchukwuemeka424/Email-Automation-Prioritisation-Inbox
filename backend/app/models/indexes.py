"""MongoDB index definitions and migration helper."""

from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.logging import get_logger

logger = get_logger(__name__)


async def _drop_index_if_exists(collection, name: str) -> None:
    try:
        await collection.drop_index(name)
        logger.info("mongodb_index_dropped", collection=collection.name, index=name)
    except Exception:
        # Index missing or incompatible name — safe to ignore
        pass


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create production indexes. Idempotent."""

    # Sparse unique indexes treat null as a real value, so multiple users with
    # link_code: null collide and block registration / Google sign-up #2+.
    # Clean legacy nulls, then use partial unique indexes on string codes only.
    await db.users.update_many(
        {"telegram.link_code": None},
        {"$unset": {"telegram.link_code": "", "telegram.link_code_expires": ""}},
    )
    await db.users.update_many(
        {"whatsapp.link_code": None},
        {"$unset": {"whatsapp.link_code": "", "whatsapp.link_code_expires": ""}},
    )
    await _drop_index_if_exists(db.users, "telegram.link_code_1")
    await _drop_index_if_exists(db.users, "whatsapp.link_code_1")

    # users
    await db.users.create_index("email", unique=True)
    await db.users.create_index("telegram.chat_id", sparse=True)
    await db.users.create_index("whatsapp.phone", sparse=True)
    for field in ("telegram.link_code", "whatsapp.link_code"):
        try:
            await db.users.create_index(
                field,
                unique=True,
                partialFilterExpression={field: {"$type": "string"}},
            )
        except Exception as exc:
            # Old sparse unique index still present — drop and recreate
            logger.warning(
                "mongodb_link_code_index_recreate",
                field=field,
                error=str(exc),
            )
            await _drop_index_if_exists(db.users, f"{field}_1")
            await db.users.create_index(
                field,
                unique=True,
                partialFilterExpression={field: {"$type": "string"}},
            )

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

    # workspaces
    await db.workspaces.create_index("owner_user_id", unique=True)
    await db.workspace_members.create_index(
        [("workspace_id", 1), ("user_id", 1)], unique=True
    )
    await db.workspace_members.create_index([("user_id", 1), ("status", 1)])
    await db.workspace_invites.create_index("invite_code", unique=True)
    await db.workspace_invites.create_index([("workspace_id", 1), ("email", 1), ("status", 1)])
    await db.workspace_invites.create_index("expires_at")

    await db.corrections.create_index([("user_id", 1), ("created_at", -1)])
    await db.corrections.create_index([("user_id", 1), ("sender_email", 1), ("kind", 1)])
    await db.corrections.create_index([("email_id", 1), ("kind", 1)])

    logger.info("mongodb_indexes_ensured")
