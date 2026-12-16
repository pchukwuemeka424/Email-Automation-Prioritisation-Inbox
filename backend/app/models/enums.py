"""Shared enumerations."""

from enum import StrEnum


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class WorkspaceRole(StrEnum):
    EXEC = "exec"
    ASSISTANT = "assistant"


class EmailProvider(StrEnum):
    GMAIL = "gmail"
    OUTLOOK = "outlook"


class SyncStatus(StrEnum):
    PENDING = "pending"
    SYNCING = "syncing"
    IDLE = "idle"
    ERROR = "error"
    DISCONNECTED = "disconnected"


class Classification(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNIMPORTANT = "UNIMPORTANT"


class ProcessingStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ActionType(StrEnum):
    REPLY_REQUIRED = "REPLY_REQUIRED"
    DOCUMENT_SUBMISSION = "DOCUMENT_SUBMISSION"
    PAYMENT_REQUIRED = "PAYMENT_REQUIRED"
    APPOINTMENT_CONFIRMATION = "APPOINTMENT_CONFIRMATION"
    MEETING_ATTENDANCE = "MEETING_ATTENDANCE"
    APPLICATION_COMPLETION = "APPLICATION_COMPLETION"
    INFORMATION_REQUESTED = "INFORMATION_REQUESTED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    REGISTRATION_REQUIRED = "REGISTRATION_REQUIRED"
    DEADLINE_APPROACHING = "DEADLINE_APPROACHING"
    FOLLOW_UP_REQUIRED = "FOLLOW_UP_REQUIRED"
    OTHER_ACTION = "OTHER_ACTION"


class ActionStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    DISMISSED = "dismissed"
    EXPIRED = "expired"


class ConversationStatus(StrEnum):
    OPEN = "open"
    WAITING = "waiting"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class NotificationChannel(StrEnum):
    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    EMAIL_DIGEST = "email_digest"  # app-internal digest only — never sends email
    IN_APP = "in_app"


class NotificationType(StrEnum):
    CRITICAL_ALERT = "critical_alert"
    HIGH_ALERT = "high_alert"
    DEADLINE_REMINDER = "deadline_reminder"
    DAILY_BRIEFING = "daily_briefing"
    ACTION_UPDATE = "action_update"


class DeliveryStatus(StrEnum):
    SCHEDULED = "scheduled"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


class AIProvider(StrEnum):
    OLLAMA = "ollama"
    OPENAI_COMPATIBLE = "openai_compatible"
