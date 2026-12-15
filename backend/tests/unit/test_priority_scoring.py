"""Unit tests for priority scoring."""

from datetime import UTC, datetime, timedelta

from app.models.enums import Classification
from app.schemas.ai import AIClassificationResult
from app.services.priority_scoring import (
    apply_marketing_heuristics,
    calculate_priority,
    score_to_category,
)


def _ai(**kwargs) -> AIClassificationResult:
    defaults = dict(
        category=Classification.MEDIUM,
        priority_score=50,
        requires_action=False,
        summary="test",
        reasoning=["r"],
        confidence=0.8,
    )
    defaults.update(kwargs)
    return AIClassificationResult(**defaults)


def test_score_ranges():
    assert score_to_category(95) == Classification.CRITICAL
    assert score_to_category(80) == Classification.HIGH
    assert score_to_category(50) == Classification.MEDIUM
    assert score_to_category(30) == Classification.LOW
    assert score_to_category(5) == Classification.UNIMPORTANT


def test_explicit_action_increases_score():
    with_action = calculate_priority(
        _ai(requires_action=True, action_type="DOCUMENT_SUBMISSION", priority_score=40)
    )
    without = calculate_priority(_ai(requires_action=False, priority_score=40))
    assert with_action.explicit_action == 25
    assert with_action.final_score > without.final_score


def test_ignored_sender_forces_unimportant():
    result = calculate_priority(_ai(requires_action=True, priority_score=90), is_ignored_sender=True)
    assert result.final_score == 0
    assert result.category == Classification.UNIMPORTANT


def test_important_sender_does_not_auto_critical():
    result = calculate_priority(
        _ai(priority_score=40, requires_action=False),
        is_important_sender=True,
    )
    assert result.sender_relationship == 15
    assert result.category != Classification.CRITICAL


def test_imminent_deadline_boost():
    deadline = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    result = calculate_priority(
        _ai(
            requires_action=True,
            action_type="PAYMENT_REQUIRED",
            deadline=deadline,
            deadline_confidence=0.9,
            priority_score=50,
        )
    )
    assert result.imminent_deadline == 25


def test_marketing_heuristics():
    h = apply_marketing_heuristics(
        "50% off sale",
        "Unsubscribe here. Shop now. Limited time offer.",
        {"list-unsubscribe": "<mailto:x>"},
    )
    assert h["is_marketing"] or h["is_newsletter"]


def test_critical_override_legal_deadline():
    deadline = (datetime.now(UTC) + timedelta(hours=12)).isoformat()
    result = calculate_priority(
        _ai(
            requires_action=True,
            action_type="DOCUMENT_SUBMISSION",
            deadline=deadline,
            deadline_confidence=0.9,
            legal_significance=True,
            administrative_significance=True,
            priority_score=40,
        )
    )
    assert result.final_score >= 90
    assert result.override_applied
