"""Timezone briefing windows, quiet hours, and sync lookback."""

from datetime import UTC, datetime

from app.core.timeutil import briefing_due, should_defer_outbound, user_local_now
from app.integrations.gmail_client import initial_sync_query
from app.integrations.outlook_client import initial_sync_filter, normalize_outlook_message


def test_initial_sync_lookback_allows_week():
    q = initial_sync_query(7, extras="in:inbox")
    assert "after:" in q
    filt = initial_sync_filter(7)
    assert "receivedDateTime ge" in filt


def test_lookback_clamped_to_30_days():
    from datetime import timedelta

    q = initial_sync_query(90, extras="")
    after = (datetime.now(UTC) - timedelta(days=30)).strftime("%Y/%m/%d")
    assert f"after:{after}" in q


def test_briefing_due_uses_user_timezone():
    user = {
        "timezone": "Africa/Lagos",
        "preferences": {
            "notifications": {
                "daily_briefing_enabled": True,
                "daily_briefing_time": "08:00",
            }
        },
    }
    # 07:05 UTC is 08:05 in Lagos (UTC+1)
    now = datetime(2026, 12, 16, 7, 5, tzinfo=UTC)
    assert briefing_due(user, now=now)
    later = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)
    assert not briefing_due(user, now=later)


def test_quiet_hours_defer_high_alerts_outside_work():
    user = {
        "timezone": "UTC",
        "preferences": {
            "notifications": {
                "quiet_hours_enabled": True,
                "working_hours_start": "09:00",
                "working_hours_end": "18:00",
                "critical_immediate": True,
            }
        },
    }
    night = datetime(2026, 12, 16, 22, 0, tzinfo=UTC)
    assert should_defer_outbound(user, "high_alert", now=night)
    assert not should_defer_outbound(user, "critical_alert", now=night)
    day = datetime(2026, 12, 16, 10, 0, tzinfo=UTC)
    assert not should_defer_outbound(user, "high_alert", now=day)


def test_user_local_now_falls_back_on_bad_timezone():
    local = user_local_now({"timezone": "Not/AZone"}, now=datetime(2026, 1, 1, tzinfo=UTC))
    assert local.tzinfo is not None


def test_outlook_normalize_keeps_attachment_metadata():
    raw = {
        "id": "m1",
        "conversationId": "t1",
        "subject": "Invoice",
        "bodyPreview": "Please pay",
        "body": {"contentType": "text", "content": "Please pay"},
        "from": {"emailAddress": {"name": "Ada", "address": "ada@example.com"}},
        "toRecipients": [],
        "ccRecipients": [],
        "receivedDateTime": "2026-12-16T10:00:00Z",
        "hasAttachments": True,
        "webLink": "https://outlook.example/m1",
        "internetMessageId": "<m1@example.com>",
        "attachments_normalized": [
            {
                "filename": "invoice.pdf",
                "mime_type": "application/pdf",
                "size": 1200,
                "attachment_id": "att1",
            }
        ],
    }
    normalized = normalize_outlook_message(raw)
    assert normalized["attachments"][0]["filename"] == "invoice.pdf"
    assert normalized["has_attachments"] is True
