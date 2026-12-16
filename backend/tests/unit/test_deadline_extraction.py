"""Unit tests for deadline extraction — never invents dates."""

from datetime import UTC, datetime

from app.services.deadline_extraction import extract_deadlines


BASE = datetime(2026, 3, 15, 12, 0, tzinfo=UTC)


def test_explicit_deadline():
    text = "Please submit documents. Deadline: March 20, 2026."
    results = extract_deadlines(text, email_received_at=BASE)
    assert len(results) >= 1
    assert results[0].resolved_at is not None
    assert results[0].verified is False


def test_relative_days():
    text = "Please respond within 3 days."
    results = extract_deadlines(text, email_received_at=BASE)
    assert any(r.deadline_type == "relative" for r in results)


def test_due_date_n_days_from_acceptance():
    text = "The due date is 14 days from your acceptance."
    results = extract_deadlines(text, email_received_at=BASE)
    assert results
    resolved = datetime.fromisoformat(results[0].resolved_at.replace("Z", "+00:00"))
    assert resolved.date().isoformat() == "2026-03-29"


def test_never_invents_without_signal():
    text = "Hope you are well. Looking forward to catching up sometime."
    results = extract_deadlines(text, email_received_at=BASE, ai_deadline=None)
    assert results == []


def test_rejects_unparseable_ai_deadline():
    results = extract_deadlines(
        "Hello",
        email_received_at=BASE,
        ai_deadline="whenever you can",
        ai_confidence=0.9,
    )
    assert results == []
