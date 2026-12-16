"""Email and classification schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SenderInfo(BaseModel):
    name: str | None = None
    email: str


class RecipientInfo(BaseModel):
    name: str | None = None
    email: str
    type: str = "to"  # to, cc, bcc


class AttachmentMeta(BaseModel):
    filename: str
    mime_type: str | None = None
    size: int | None = None
    attachment_id: str | None = None


class EmailListItem(BaseModel):
    id: str
    account_id: str
    provider: str
    sender: SenderInfo
    subject: str
    snippet: str | None = None
    received_at: datetime
    classification: str | None = None
    priority_score: int | None = None
    requires_action: bool = False
    ai_summary: str | None = None
    provider_thread_id: str | None = None
    has_attachments: bool = False
    nearest_deadline: datetime | None = None


class EmailDetail(EmailListItem):
    body_text: str | None = None
    body_html_sanitized: str | None = None
    recipients: list[RecipientInfo] = []
    attachments: list[AttachmentMeta] = []
    classification_explanation: list[str] = []
    ai_confidence: float | None = None
    provider_web_link: str | None = None
    conversation_id: str | None = None
    detected_actions: list[dict[str, Any]] = []
    extracted_deadlines: list[dict[str, Any]] = []
    body_redacted: bool = False
    suggested_reply: str | None = None
    user_corrections: list[str] = []


class EmailFilters(BaseModel):
    classification: str | None = None
    min_priority: int | None = None
    requires_action: bool | None = None
    has_upcoming_deadline: bool | None = None
    account_id: str | None = None
    search: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)


class PaginatedEmails(BaseModel):
    items: list[EmailListItem]
    total: int
    page: int
    page_size: int
    pages: int
