"""Action and conversation schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ActionStatus, ActionType, ConversationStatus


class ActionResponse(BaseModel):
    id: str
    email_id: str
    conversation_id: str | None = None
    action_type: ActionType
    description: str
    sender: str | None = None
    subject: str | None = None
    priority: int
    confidence: float
    deadline: datetime | None = None
    deadline_verified: bool = False
    status: ActionStatus
    ai_explanation: str | None = None
    suggested_resolution: bool = False
    suggested_resolution_reason: str | None = None
    snoozed_until: datetime | None = None
    user_notes: str | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    suggested_reply: str | None = None
    escalated: bool = False
    escalation_note: str | None = None


class ActionUpdateRequest(BaseModel):
    status: ActionStatus | None = None
    deadline: datetime | None = None
    snoozed_until: datetime | None = None
    clear_snooze: bool = False
    notes: str | None = Field(default=None, max_length=2000)
    suggested_resolution: bool | None = None


class ActionBulkRequest(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=100)
    status: ActionStatus


class ConversationResponse(BaseModel):
    id: str
    account_id: str
    provider_thread_id: str
    email_ids: list[str]
    participants: list[str]
    summary: str | None = None
    original_request: str | None = None
    latest_development: str | None = None
    outstanding_actions: list[str] = []
    deadline: datetime | None = None
    latest_activity: datetime
    priority: int
    status: ConversationStatus
    email_count: int = 0
    waiting_on: str | None = None
    suggested_status: str | None = None


class ConversationUpdateRequest(BaseModel):
    status: ConversationStatus


class EscalateRequest(BaseModel):
    note: str = Field(min_length=1, max_length=500)


class CorrectionRequest(BaseModel):
    kind: str = Field(pattern="^(not_important|always_vip|wrong_deadline|not_action)$")
    note: str | None = Field(default=None, max_length=500)


class PaginatedActions(BaseModel):
    items: list[ActionResponse]
    total: int
    page: int
    page_size: int
    pages: int


class PaginatedConversations(BaseModel):
    items: list[ConversationResponse]
    total: int
    page: int
    page_size: int
    pages: int
