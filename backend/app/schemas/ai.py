"""Validated AI structured output schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.enums import ActionType, Classification


class AIClassificationResult(BaseModel):
    """Strict schema for LLM structured JSON output."""

    category: Classification
    priority_score: int = Field(ge=0, le=100)
    requires_action: bool
    action_type: ActionType | None = None
    action_description: str | None = Field(default=None, max_length=500)
    deadline: str | None = None  # ISO date string or null — never invent
    deadline_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    deadline_verified: bool = False
    summary: str = Field(max_length=1000)
    reasoning: list[str] = Field(default_factory=list, max_length=20)
    confidence: float = Field(ge=0.0, le=1.0)
    intent: str | None = None
    financial_significance: bool = False
    legal_significance: bool = False
    administrative_significance: bool = False
    is_marketing: bool = False
    is_newsletter: bool = False
    is_automated: bool = False
    suggested_resolution: bool = False
    suggested_resolution_reason: str | None = None

    @field_validator("deadline")
    @classmethod
    def empty_deadline_to_none(cls, v: str | None) -> str | None:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v.strip()

    @field_validator("action_type", mode="before")
    @classmethod
    def normalize_action_type(cls, v: object) -> object:
        if v is None or v == "" or v == "null":
            return None
        if isinstance(v, str):
            return v.upper().replace(" ", "_")
        return v

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, v: object) -> object:
        if isinstance(v, str):
            return v.upper()
        return v


class PriorityBreakdown(BaseModel):
    explicit_action: int = 0
    imminent_deadline: int = 0
    administrative: int = 0
    sender_relationship: int = 0
    significance: int = 0
    escalation: int = 0
    penalties: int = 0
    override_applied: bool = False
    override_reason: str | None = None
    raw_score: int = 0
    final_score: int = 0
    category: Classification = Classification.UNIMPORTANT


class DeadlineExtraction(BaseModel):
    raw_text: str | None = None
    resolved_at: str | None = None  # ISO datetime
    confidence: float = 0.0
    verified: bool = False
    deadline_type: Literal[
        "explicit",
        "relative",
        "meeting",
        "payment",
        "submission",
        "application",
        "other",
    ] | None = None
