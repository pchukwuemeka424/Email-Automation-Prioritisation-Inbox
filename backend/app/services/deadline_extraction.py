"""Deadline extraction — never invents deadlines."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser

from app.schemas.ai import DeadlineExtraction

EXPLICIT_PATTERNS = [
    re.compile(
        r"\b(?:deadline|due(?:\s+date)?|submit(?:ted)?\s+by|by\s+(?:no\s+later\s+than\s+)?|"
        r"expires?(?:\s+on)?|closing\s+date|must\s+be\s+(?:received|submitted|completed)\s+by|"
        r"no\s+later\s+than)\s*:?\s*"
        r"((?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
        r"\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|"
        r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s*\d{4})?"
        r"(?:\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)?)"
        r")",
        re.IGNORECASE,
    ),
]

RELATIVE_PATTERNS = [
    (re.compile(r"\bwithin\s+(\d+)\s+days?\b", re.I), lambda n, base: base + timedelta(days=n)),
    (re.compile(r"\bin\s+(\d+)\s+days?\b", re.I), lambda n, base: base + timedelta(days=n)),
    (
        re.compile(
            r"\b(?:due(?:\s+date)?|deadline)\s+(?:is\s+)?(\d+)\s+days?\b",
            re.I,
        ),
        lambda n, base: base + timedelta(days=n),
    ),
    (
        re.compile(
            r"\b(\d+)\s+days?\s+from\s+(?:your\s+)?(?:acceptance|receipt|today|now)\b",
            re.I,
        ),
        lambda n, base: base + timedelta(days=n),
    ),
    (re.compile(r"\bby\s+tomorrow\b", re.I), lambda n, base: base + timedelta(days=1)),
    (re.compile(r"\bby\s+end\s+of\s+(?:the\s+)?week\b", re.I), lambda n, base: base + timedelta(days=(6 - base.weekday()) % 7 or 7)),
    (re.compile(r"\bwithin\s+(\d+)\s+hours?\b", re.I), lambda n, base: base + timedelta(hours=n)),
]


def _parse_date_safe(text: str, default_tz: ZoneInfo, base: datetime) -> datetime | None:
    try:
        dt = date_parser.parse(text, fuzzy=True, default=base.replace(tzinfo=None))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=default_tz)
        return dt.astimezone(UTC)
    except (ValueError, OverflowError, TypeError):
        return None


def extract_deadlines(
    text: str,
    *,
    email_received_at: datetime,
    timezone: str = "UTC",
    ai_deadline: str | None = None,
    ai_confidence: float = 0.0,
) -> list[DeadlineExtraction]:
    """Extract deadlines from email text. Never invents dates."""
    results: list[DeadlineExtraction] = []
    try:
        tz = ZoneInfo(timezone)
    except Exception:
        tz = ZoneInfo("UTC")

    base = email_received_at
    if base.tzinfo is None:
        base = base.replace(tzinfo=UTC)

    for pattern in EXPLICIT_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(1).strip()
            resolved = _parse_date_safe(raw, tz, base)
            if resolved and resolved > base - timedelta(days=1):
                results.append(
                    DeadlineExtraction(
                        raw_text=raw,
                        resolved_at=resolved.isoformat(),
                        confidence=0.85,
                        verified=False,
                        deadline_type="explicit",
                    )
                )

    for pattern, resolver in RELATIVE_PATTERNS:
        match = pattern.search(text)
        if match:
            groups = match.groups()
            n = int(groups[0]) if groups else 0
            try:
                resolved = resolver(n, base.astimezone(tz))
                if resolved.tzinfo is None:
                    resolved = resolved.replace(tzinfo=tz)
                results.append(
                    DeadlineExtraction(
                        raw_text=match.group(0),
                        resolved_at=resolved.astimezone(UTC).isoformat(),
                        confidence=0.7,
                        verified=False,
                        deadline_type="relative",
                    )
                )
            except Exception:
                continue

    # Incorporate AI suggestion only if parseable — never invent
    if ai_deadline and ai_confidence >= 0.4:
        resolved = _parse_date_safe(ai_deadline, tz, base)
        if resolved:
            # Avoid duplicates within 1 hour
            duplicate = any(
                r.resolved_at
                and abs(
                    (
                        datetime.fromisoformat(r.resolved_at.replace("Z", "+00:00")) - resolved
                    ).total_seconds()
                )
                < 3600
                for r in results
            )
            if not duplicate:
                results.append(
                    DeadlineExtraction(
                        raw_text=ai_deadline,
                        resolved_at=resolved.isoformat(),
                        confidence=min(ai_confidence, 0.9),
                        verified=False,
                        deadline_type="explicit",
                    )
                )

    # Sort by confidence descending, keep top 3
    results.sort(key=lambda d: d.confidence, reverse=True)
    return results[:3]


def best_deadline(extractions: list[DeadlineExtraction]) -> dict[str, Any] | None:
    if not extractions:
        return None
    best = extractions[0]
    return {
        "deadline": best.resolved_at,
        "confidence": best.confidence,
        "verified": best.verified,
        "raw_text": best.raw_text,
        "type": best.deadline_type,
    }
