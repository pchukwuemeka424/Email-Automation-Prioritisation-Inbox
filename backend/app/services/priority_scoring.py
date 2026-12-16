"""Deterministic priority scoring engine (0–100)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from app.models.enums import Classification
from app.schemas.ai import AIClassificationResult, PriorityBreakdown

# Default point weights (configurable via user preferences override)
WEIGHTS = {
    "explicit_action": 25,
    "imminent_deadline": 25,
    "administrative": 20,
    "sender_relationship": 15,
    "significance": 10,
    "escalation": 5,
}

PENALTIES = {
    "marketing": -30,
    "newsletter": -25,
    "automated": -15,
    "promotional": -20,
}

RANGES = [
    (90, 100, Classification.CRITICAL),
    (75, 89, Classification.HIGH),
    (45, 74, Classification.MEDIUM),
    (20, 44, Classification.LOW),
    (0, 19, Classification.UNIMPORTANT),
]


def score_to_category(score: int) -> Classification:
    score = max(0, min(100, score))
    for low, high, cat in RANGES:
        if low <= score <= high:
            return cat
    return Classification.UNIMPORTANT


def calculate_priority(
    ai: AIClassificationResult,
    *,
    is_important_sender: bool = False,
    is_trusted_org: bool = False,
    is_ignored_sender: bool = False,
    conversation_escalation: bool = False,
    email_received_at: datetime | None = None,
    weights: dict[str, int] | None = None,
    correction_not_important: bool = False,
    correction_always_vip: bool = False,
    correction_wrong_deadline: bool = False,
    correction_not_action: bool = False,
) -> PriorityBreakdown:
    w = {**WEIGHTS, **(weights or {})}
    breakdown = PriorityBreakdown()

    if is_ignored_sender or correction_not_important:
        breakdown.penalties = -50
        breakdown.raw_score = 0
        breakdown.final_score = 0
        breakdown.category = Classification.UNIMPORTANT
        return breakdown

    if (ai.requires_action and ai.action_type) and not correction_not_action:
        breakdown.explicit_action = w["explicit_action"]

    # Deadline imminence
    if ai.deadline and ai.deadline_confidence >= 0.5 and not correction_wrong_deadline:
        try:
            deadline = datetime.fromisoformat(ai.deadline.replace("Z", "+00:00"))
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=UTC)
            now = email_received_at or datetime.now(UTC)
            if now.tzinfo is None:
                now = now.replace(tzinfo=UTC)
            delta = deadline - now
            if delta <= timedelta(days=3):
                breakdown.imminent_deadline = w["imminent_deadline"]
            elif delta <= timedelta(days=7):
                breakdown.imminent_deadline = int(w["imminent_deadline"] * 0.6)
            elif delta <= timedelta(days=14):
                breakdown.imminent_deadline = int(w["imminent_deadline"] * 0.3)
        except ValueError:
            pass

    if ai.administrative_significance or ai.legal_significance:
        breakdown.administrative = w["administrative"]

    if is_important_sender or is_trusted_org or correction_always_vip:
        # Important senders do NOT auto-make critical — contextual only
        breakdown.sender_relationship = w["sender_relationship"]

    if ai.financial_significance or ai.legal_significance:
        breakdown.significance = w["significance"]

    if conversation_escalation:
        breakdown.escalation = w["escalation"]

    penalties = 0
    if ai.is_marketing:
        penalties += PENALTIES["marketing"]
        # Extra down-weight for promotional traffic that still reaches scoring
        penalties += PENALTIES["promotional"]
    if ai.is_newsletter:
        penalties += PENALTIES["newsletter"]
    if ai.is_automated and not ai.requires_action:
        penalties += PENALTIES["automated"]
    breakdown.penalties = penalties

    raw = (
        breakdown.explicit_action
        + breakdown.imminent_deadline
        + breakdown.administrative
        + breakdown.sender_relationship
        + breakdown.significance
        + breakdown.escalation
        + breakdown.penalties
    )
    # Blend with AI score (deterministic rules dominate)
    blended = int(raw * 0.7 + ai.priority_score * 0.3)
    final = max(0, min(100, blended))

    # Critical overrides
    override_reason = None
    if (
        ai.deadline
        and ai.deadline_confidence >= 0.7
        and ai.requires_action
        and (ai.legal_significance or ai.administrative_significance)
    ):
        try:
            deadline = datetime.fromisoformat(ai.deadline.replace("Z", "+00:00"))
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=UTC)
            now = email_received_at or datetime.now(UTC)
            if now.tzinfo is None:
                now = now.replace(tzinfo=UTC)
            if deadline - now <= timedelta(days=2):
                final = max(final, 92)
                override_reason = "Critical deadline with serious consequences"
        except ValueError:
            pass

    if ai.legal_significance and ai.requires_action and final < 75:
        final = max(final, 80)
        override_reason = override_reason or "Legal significance with required action"

    breakdown.raw_score = raw
    breakdown.final_score = final
    breakdown.override_applied = override_reason is not None
    breakdown.override_reason = override_reason
    breakdown.category = score_to_category(final)
    return breakdown


def apply_marketing_heuristics(subject: str, body: str, headers: dict[str, Any] | None = None) -> dict[str, bool]:
    """Deterministic marketing/newsletter signals."""
    headers = headers or {}
    text = f"{subject}\n{body}".lower()
    list_unsub = bool(headers.get("list-unsubscribe") or headers.get("List-Unsubscribe"))
    marketing_phrases = [
        "unsubscribe",
        "% off",
        "limited time offer",
        "shop now",
        "view in browser",
        "email preferences",
        "you are receiving this",
    ]
    newsletter_phrases = ["newsletter", "weekly digest", "monthly roundup", "this week in"]
    automated = any(
        x in (headers.get("auto-submitted") or "").lower()
        for x in ("auto-replied", "auto-generated")
    ) or "noreply" in text[:500] or "no-reply" in text[:500]

    return {
        "is_marketing": list_unsub or sum(1 for p in marketing_phrases if p in text) >= 2,
        "is_newsletter": any(p in text for p in newsletter_phrases) or list_unsub,
        "is_automated": automated,
    }


def is_promotional_noise(
    *,
    heuristics: dict[str, bool] | None = None,
    label_ids: list[str] | None = None,
    categories: list[str] | None = None,
) -> bool:
    """True when mail is spam/promo/newsletter and should skip AI + actions."""
    from app.integrations.gmail_client import GMAIL_SKIP_LABELS, should_skip_gmail_labels

    if should_skip_gmail_labels(label_ids):
        return True
    cats = {c.lower() for c in (categories or [])}
    if cats.intersection(
        {
            "promotions",
            "social",
            "spam",
            "trash",
            "clutter",
            "junk",
            "newsletter",
        }
    ):
        return True
    # Also treat raw CATEGORY_* style values
    if label_ids and GMAIL_SKIP_LABELS.intersection(label_ids):
        return True
    h = heuristics or {}
    if h.get("is_marketing") or h.get("is_newsletter"):
        return True
    return False
