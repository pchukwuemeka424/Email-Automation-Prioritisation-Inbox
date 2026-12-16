"""Action detection engine — user must confirm completion."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Any

from app.models.enums import ActionStatus, ActionType
from app.schemas.ai import AIClassificationResult

ACTION_KEYWORDS: dict[ActionType, list[str]] = {
    ActionType.REPLY_REQUIRED: [
        "please reply",
        "please respond",
        "awaiting your reply",
        "get back to us",
        "let us know",
        "your response is required",
        "would this be of interest",
        "would this be of any interest",
        "are you interested",
        "to accept or decline",
        "accept or decline",
    ],
    ActionType.DOCUMENT_SUBMISSION: [
        "submit documents",
        "provide documents",
        "upload documents",
        "send the following documents",
        "additional documents required",
        "supporting documents",
        "attach your",
    ],
    ActionType.PAYMENT_REQUIRED: [
        "payment due",
        "please pay",
        "invoice attached",
        "outstanding balance",
        "make a payment",
        "payment required",
    ],
    ActionType.APPOINTMENT_CONFIRMATION: [
        "confirm your appointment",
        "confirm attendance",
        "rsvp",
        "please confirm",
    ],
    ActionType.MEETING_ATTENDANCE: [
        "meeting invitation",
        "you are invited",
        "join the meeting",
        "calendar invite",
    ],
    ActionType.APPLICATION_COMPLETION: [
        "complete your application",
        "finish your application",
        "application incomplete",
        "submit your application",
    ],
    ActionType.INFORMATION_REQUESTED: [
        "please provide",
        "need the following information",
        "could you send",
        "we need your",
    ],
    ActionType.REVIEW_REQUIRED: [
        "please review",
        "for your review",
        "kindly review",
        "invitation to review",
        "invitation to re-review",
        "re-review a revised",
        "peer review",
        "check activity",
        "check your account",
        "review your account",
        "if this wasn't you",
        "if this was not you",
        "if you did not",
    ],
    ActionType.APPROVAL_REQUIRED: [
        "awaiting approval",
        "please approve",
        "your approval is required",
        "sign off on",
    ],
    ActionType.REGISTRATION_REQUIRED: [
        "please register",
        "registration required",
        "sign up by",
    ],
    ActionType.FOLLOW_UP_REQUIRED: [
        "following up",
        "friendly reminder",
        "second reminder",
        "still waiting",
        "have not received",
    ],
    ActionType.OTHER_ACTION: [
        "immediate investigation",
        "investigation is recommended",
        "immediate action is recommended",
        "requires reboot",
        "requires immediate attention",
        "action is recommended",
    ],
}

NO_ACTION_HINTS = (
    "no explicit action required",
    "no action required",
    "no further action",
    "you don't need to do anything",
    "you do not need to do anything",
)

ACTION_HINTS = (
    "requires a response",
    "requires action",
    "requires immediate",
    "explicit request",
    "explicitly request",
    "professional obligation",
    "invitation to review",
    "re-review",
    "peer review",
    "check activity",
    "check their account",
    "investigation is recommended",
    "would this be of interest",
    "to accept or decline",
    "need for prompt action",
    "requires a password",
)

COMPLETION_SIGNALS = [
    r"\b(?:we have received|successfully submitted|application is complete|"
    r"payment (?:has been )?received|thank you for (?:submitting|providing|sending)|"
    r"no further action (?:is )?required|this (?:matter|request) (?:has been )?resolved|"
    r"marked as complete)\b",
]


def detect_action_type_rules(subject: str, body: str) -> ActionType | None:
    text = f"{subject}\n{body}".lower()
    scores: dict[ActionType, int] = {}
    for action_type, phrases in ACTION_KEYWORDS.items():
        hits = sum(1 for p in phrases if p in text)
        if hits:
            scores[action_type] = scores.get(action_type, 0) + hits
    if not scores:
        return None
    return max(scores, key=scores.get)  # type: ignore[arg-type]


def infer_requires_action(
    ai: AIClassificationResult,
    *,
    subject: str,
    body: str,
) -> bool:
    """True when the mail needs a user follow-up, even if the model flag is unset."""
    if ai.requires_action or ai.action_type is not None:
        return True
    if detect_action_type_rules(subject, body) is not None:
        return True
    blob = " ".join(
        [
            subject or "",
            body or "",
            ai.summary or "",
            " ".join(ai.reasoning or []),
            ai.intent or "",
            ai.action_description or "",
        ]
    ).lower()
    if any(hint in blob for hint in NO_ACTION_HINTS) and not ai.requires_action:
        # Still allow rule hits above; otherwise treat explicit "no action" as noise.
        if detect_action_type_rules(subject, body) is None:
            return False
    return any(hint in blob for hint in ACTION_HINTS)


def detect_suggested_resolution(subject: str, body: str) -> tuple[bool, str | None]:
    text = f"{subject}\n{body}"
    for pattern in COMPLETION_SIGNALS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return True, f"Possible completion signal: '{match.group(0)}'"
    return False, None


def build_deduplication_key(
    user_id: str,
    conversation_id: str | None,
    action_type: ActionType,
    description: str,
) -> str:
    """Stable key to prevent duplicate actions for the same obligation."""
    base = f"{user_id}:{conversation_id or 'none'}:{action_type.value}:{description[:80].lower().strip()}"
    return hashlib.sha256(base.encode()).hexdigest()


def merge_action_from_ai(
    ai: AIClassificationResult,
    *,
    subject: str,
    body: str,
    email_id: str,
    conversation_id: str | None,
    user_id: str,
    sender: str,
    priority: int,
    deadline: datetime | None,
    deadline_verified: bool,
) -> dict[str, Any] | None:
    """Build an action document. Never auto-completes."""
    rule_type = detect_action_type_rules(subject, f"{body}\n{ai.summary or ''}")
    action_type = ai.action_type or rule_type
    requires = infer_requires_action(ai, subject=subject, body=body)

    if not requires:
        return None
    if action_type is None:
        action_type = ActionType.OTHER_ACTION

    description = (
        ai.action_description
        or f"{action_type.value.replace('_', ' ').title()} regarding: {subject[:120]}"
    )
    suggested, reason = detect_suggested_resolution(subject, body)
    if ai.suggested_resolution:
        suggested = True
        reason = ai.suggested_resolution_reason or reason

    now = datetime.now(UTC)
    dedup = build_deduplication_key(user_id, conversation_id, action_type, description)

    return {
        "user_id": user_id,
        "email_id": email_id,
        "conversation_id": conversation_id,
        "action_type": action_type.value,
        "description": description,
        "sender": sender,
        "subject": subject,
        "priority": priority,
        "confidence": ai.confidence,
        "deadline": deadline,
        "deadline_verified": deadline_verified,
        "status": ActionStatus.PENDING.value,
        "ai_explanation": "; ".join(ai.reasoning) if ai.reasoning else None,
        "suggested_resolution": suggested,
        "suggested_resolution_reason": reason,
        # suggested_resolution is for USER verification — never auto-complete
        "snoozed_until": None,
        "completed_at": None,
        "deduplication_key": dedup,
        "created_at": now,
        "updated_at": now,
    }
