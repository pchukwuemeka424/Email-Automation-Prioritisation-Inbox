"""Unit tests for action detection."""

from app.models.enums import ActionType
from app.schemas.ai import AIClassificationResult
from app.services.action_detection import (
    build_deduplication_key,
    detect_action_type_rules,
    detect_suggested_resolution,
    merge_action_from_ai,
)


def test_detect_document_submission():
    t = detect_action_type_rules(
        "Additional Documents Required",
        "Please submit the requested documents to continue.",
    )
    assert t == ActionType.DOCUMENT_SUBMISSION


def test_detect_payment():
    t = detect_action_type_rules("Invoice", "Payment due by Friday. Please pay the outstanding balance.")
    assert t == ActionType.PAYMENT_REQUIRED


def test_suggested_resolution_not_auto_complete():
    suggested, reason = detect_suggested_resolution(
        "Received",
        "Thank you for submitting your documents. We have received everything.",
    )
    assert suggested is True
    assert reason is not None


def test_dedup_key_stable():
    a = build_deduplication_key("u1", "c1", ActionType.REPLY_REQUIRED, "Please reply")
    b = build_deduplication_key("u1", "c1", ActionType.REPLY_REQUIRED, "Please reply")
    assert a == b


def test_merge_never_sets_completed():
    ai = AIClassificationResult(
        category="HIGH",
        priority_score=80,
        requires_action=True,
        action_type=ActionType.REPLY_REQUIRED,
        action_description="Reply to request",
        summary="Needs reply",
        reasoning=["explicit"],
        confidence=0.9,
        suggested_resolution=True,
        suggested_resolution_reason="Looks done",
    )
    doc = merge_action_from_ai(
        ai,
        subject="Re: docs",
        body="We have received your documents",
        email_id="e1",
        conversation_id="c1",
        user_id="u1",
        sender="a@b.com",
        priority=80,
        deadline=None,
        deadline_verified=False,
    )
    assert doc is not None
    assert doc["status"] == "pending"
    assert doc["suggested_resolution"] is True
    assert doc["completed_at"] is None
