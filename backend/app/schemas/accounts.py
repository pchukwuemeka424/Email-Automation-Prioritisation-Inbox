"""Email account and settings schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import AIProvider, EmailProvider, SyncStatus


class EmailAccountResponse(BaseModel):
    id: str
    provider: EmailProvider
    email_address: str
    display_name: str | None = None
    sync_status: SyncStatus
    last_synced_at: datetime | None = None
    granted_scopes: list[str]
    created_at: datetime
    error_message: str | None = None


class OAuthStartResponse(BaseModel):
    authorization_url: str
    state: str


class TelegramLinkResponse(BaseModel):
    link_code: str
    bot_username: str
    deep_link: str
    expires_in_seconds: int = 600


class NotificationPreferences(BaseModel):
    critical_immediate: bool = True
    high_prompt: bool = True
    medium_in_digest: bool = True
    low_in_daily: bool = True
    daily_briefing_enabled: bool = True
    daily_briefing_time: str = "08:00"
    deadline_reminders: list[int] = Field(default_factory=lambda: [7, 3, 1, 0])
    working_hours_start: str = "09:00"
    working_hours_end: str = "18:00"
    quiet_hours_enabled: bool = False


class UserPreferencesUpdate(BaseModel):
    timezone: str | None = None
    monitoring_frequency_seconds: int | None = Field(default=None, ge=60, le=3600)
    priority_thresholds: dict[str, int] | None = None
    notifications: NotificationPreferences | None = None
    important_senders: list[str] | None = None
    trusted_organisations: list[str] | None = None
    ignored_senders: list[str] | None = None
    ai_provider: AIProvider | None = None
    ai_model: str | None = None
    data_retention_days: int | None = Field(default=None, ge=30, le=3650)
    privacy_local_ai_preferred: bool | None = None
    important_only: bool | None = None


class UserPreferencesResponse(BaseModel):
    timezone: str
    monitoring_frequency_seconds: int
    priority_thresholds: dict[str, int]
    notifications: NotificationPreferences
    important_senders: list[str]
    trusted_organisations: list[str]
    ignored_senders: list[str]
    ai_provider: AIProvider
    ai_model: str
    data_retention_days: int
    privacy_local_ai_preferred: bool
    important_only: bool = True


class OverviewStats(BaseModel):
    total_emails_monitored: int
    critical_emails: int
    high_priority_emails: int
    pending_actions: int
    upcoming_deadlines: int
    overdue_actions: int
    unresolved_conversations: int
    accounts_connected: int


class AnalyticsResponse(BaseModel):
    email_volume: list[dict[str, Any]]
    priority_distribution: list[dict[str, Any]]
    actions_by_status: list[dict[str, Any]]
    sender_importance: list[dict[str, Any]]
    category_distribution: list[dict[str, Any]]
    action_completion_trends: list[dict[str, Any]]
