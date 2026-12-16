"""Application configuration via environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "INBOX SENTINEL AI"
    app_env: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    frontend_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"
    allowed_origins: str = "http://localhost:3000"

    # Security
    secret_key: str = Field(min_length=32)
    encryption_key: str = Field(min_length=32)  # Fernet key or 32-byte secret
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    password_reset_expire_minutes: int = 60
    jwt_algorithm: str = "HS256"

    # MongoDB
    mongodb_uri: str = "mongodb://mongodb:27017"
    mongodb_db: str = "inbox_sentinel"

    # Redis / Celery
    redis_url: str = "redis://redis:6379/0"
    celery_broker_url: str = "redis://redis:6379/1"
    celery_result_backend: str = "redis://redis:6379/2"

    # Gmail OAuth (gmail.readonly only)
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/oauth/gmail/callback"
    # Identity + read-only Gmail — never request modify/send scopes
    gmail_scopes: str = (
        "openid email profile https://www.googleapis.com/auth/gmail.readonly"
    )
    gmail_pubsub_topic: str = ""
    gmail_watch_enabled: bool = False

    # Microsoft OAuth (Mail.Read only)
    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    microsoft_tenant_id: str = "common"
    microsoft_redirect_uri: str = (
        "http://localhost:8000/api/v1/oauth/outlook/callback"
    )
    microsoft_scopes: str = "offline_access User.Read Mail.Read"

    # Telegram
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""
    telegram_bot_username: str = ""
    # Local/dev: poll getUpdates when a public webhook URL is unavailable
    telegram_use_polling: bool = True

    # AI
    ai_provider: Literal["ollama", "openai_compatible"] = "openai_compatible"
    ai_model: str = "llama3.2"
    ollama_base_url: str = "http://ollama:11434"
    openai_compatible_base_url: str = ""
    openai_compatible_api_key: str = ""
    ai_temperature: float = 0.1
    ai_max_tokens: int = 2048
    ai_timeout_seconds: int = 120

    # Sync
    email_sync_interval_seconds: int = 120
    email_initial_sync_days: int = 7  # first import lookback; clamped to 0–30 days
    email_sync_batch_size: int = 25
    # Extra Gmail search operators appended to initial sync (spam/promo exclusion)
    email_sync_query_extras: str = (
        "in:inbox -in:spam -in:trash -category:promotions -category:social"
    )
    skip_promotions: bool = True
    important_min_priority: int = 75

    # Rate limiting
    rate_limit_per_minute: int = 120

    # Transactional mail for password reset — never the connected mailbox
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True

    # Backups
    backup_dir: str = "/data/backups"

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def strip_origins(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def gmail_scope_list(self) -> list[str]:
        return [s.strip() for s in self.gmail_scopes.split() if s.strip()]

    @property
    def microsoft_scope_list(self) -> list[str]:
        return [s.strip() for s in self.microsoft_scopes.split() if s.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
