"""AI schema validation tests."""

import pytest
from pydantic import ValidationError

from app.schemas.ai import AIClassificationResult


def test_valid_schema():
    result = AIClassificationResult(
        category="HIGH",
        priority_score=86,
        requires_action=True,
        action_type="DOCUMENT_SUBMISSION",
        action_description="Submit requested documents",
        deadline=None,
        deadline_confidence=0,
        summary="The sender requests additional documents.",
        reasoning=["Explicit request for documents"],
        confidence=0.94,
    )
    assert result.category.value == "HIGH"
    assert result.deadline is None


def test_rejects_invalid_score():
    with pytest.raises(ValidationError):
        AIClassificationResult(
            category="HIGH",
            priority_score=150,
            requires_action=False,
            summary="x",
            confidence=0.5,
        )


def test_empty_deadline_becomes_none():
    result = AIClassificationResult(
        category="LOW",
        priority_score=20,
        requires_action=False,
        summary="x",
        confidence=0.5,
        deadline="  ",
    )
    assert result.deadline is None


def test_category_normalized():
    result = AIClassificationResult(
        category="critical",
        priority_score=95,
        requires_action=True,
        summary="x",
        confidence=0.9,
    )
    assert result.category.value == "CRITICAL"
