"""Important-only sync filters, promotional skip, and scoring gates."""

from app.integrations.gmail_client import (
    gmail_categories_from_labels,
    initial_sync_query,
    should_skip_gmail_labels,
)
from app.integrations.outlook_client import should_skip_outlook_message
from app.models.enums import Classification
from app.schemas.ai import AIClassificationResult
from app.services.priority_scoring import (
    apply_marketing_heuristics,
    calculate_priority,
    is_promotional_noise,
)


def test_initial_sync_query_excludes_spam_and_promotions():
    q = initial_sync_query(0, extras="in:inbox -in:spam -category:promotions")
    assert "after:" in q
    assert "in:inbox" in q
    assert "-in:spam" in q
    assert "-category:promotions" in q


def test_should_skip_gmail_labels():
    assert should_skip_gmail_labels(["INBOX", "CATEGORY_PROMOTIONS"])
    assert should_skip_gmail_labels(["SPAM"])
    assert should_skip_gmail_labels(["CATEGORY_SOCIAL", "UNREAD"])
    assert not should_skip_gmail_labels(["INBOX", "IMPORTANT", "UNREAD"])
    assert not should_skip_gmail_labels([])


def test_gmail_categories_from_labels():
    cats = gmail_categories_from_labels(["INBOX", "CATEGORY_PROMOTIONS", "UNREAD"])
    assert "promotions" in cats
    assert "inbox" in cats


def test_outlook_skip_other_inference():
    assert should_skip_outlook_message({"inferenceClassification": "other"})
    assert not should_skip_outlook_message({"inferenceClassification": "focused"})


def test_is_promotional_noise_from_heuristics_and_labels():
    h = apply_marketing_heuristics(
        "Weekly digest",
        "You are receiving this newsletter. Unsubscribe here.",
        {"list-unsubscribe": "<mailto:x>"},
    )
    assert is_promotional_noise(heuristics=h)
    assert is_promotional_noise(label_ids=["CATEGORY_PROMOTIONS"])
    assert is_promotional_noise(categories=["clutter"])
    assert not is_promotional_noise(
        heuristics={"is_marketing": False, "is_newsletter": False},
        label_ids=["INBOX"],
        categories=["inbox"],
    )


def test_promotional_penalty_applied_to_marketing():
    ai = AIClassificationResult(
        category=Classification.MEDIUM,
        priority_score=60,
        requires_action=False,
        summary="sale",
        reasoning=["r"],
        confidence=0.7,
        is_marketing=True,
    )
    with_mkt = calculate_priority(ai)
    clean = calculate_priority(
        AIClassificationResult(
            category=Classification.MEDIUM,
            priority_score=60,
            requires_action=False,
            summary="note",
            reasoning=["r"],
            confidence=0.7,
            is_marketing=False,
        )
    )
    assert with_mkt.penalties <= -50  # marketing + promotional
    assert with_mkt.final_score < clean.final_score
    assert with_mkt.category in {Classification.LOW, Classification.UNIMPORTANT}


def test_important_threshold_score_bands():
    assert Classification.HIGH == Classification("HIGH")
    # Priority ≥ 75 maps to HIGH or CRITICAL
    from app.services.priority_scoring import score_to_category

    assert score_to_category(75) == Classification.HIGH
    assert score_to_category(74) == Classification.MEDIUM
