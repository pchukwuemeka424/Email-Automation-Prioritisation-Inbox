"""Timezone and working-hours helpers for briefings and alert dispatch."""

from __future__ import annotations

from datetime import UTC, datetime, time
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def resolve_timezone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo((name or "UTC").strip() or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def user_local_now(user: dict[str, Any], *, now: datetime | None = None) -> datetime:
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    return current.astimezone(resolve_timezone(user.get("timezone")))


def parse_hhmm(value: str | None, default: str) -> time:
    raw = (value or default).strip()
    try:
        hour, minute = map(int, raw.split(":")[:2])
        return time(hour=max(0, min(23, hour)), minute=max(0, min(59, minute)))
    except (TypeError, ValueError):
        hour, minute = map(int, default.split(":")[:2])
        return time(hour=hour, minute=minute)


def notification_prefs(user: dict[str, Any]) -> dict[str, Any]:
    return ((user.get("preferences") or {}).get("notifications") or {})


def in_working_hours(user: dict[str, Any], *, now: datetime | None = None) -> bool:
    prefs = notification_prefs(user)
    local = user_local_now(user, now=now)
    start = parse_hhmm(prefs.get("working_hours_start"), "09:00")
    end = parse_hhmm(prefs.get("working_hours_end"), "18:00")
    current = local.timetz().replace(tzinfo=None)
    if start <= end:
        return start <= current < end
    return current >= start or current < end


def should_defer_outbound(
    user: dict[str, Any],
    notification_type: str | None,
    *,
    now: datetime | None = None,
) -> bool:
    """Hold non-critical messenger alerts during quiet/working-hours windows."""
    prefs = notification_prefs(user)
    ntype = (notification_type or "").lower()
    if ntype in {"daily_briefing", "critical_alert"} and (
        ntype == "daily_briefing" or prefs.get("critical_immediate", True)
    ):
        return False
    if prefs.get("quiet_hours_enabled") and not in_working_hours(user, now=now):
        return True
    return False


def briefing_due(user: dict[str, Any], *, now: datetime | None = None, window_minutes: int = 10) -> bool:
    prefs = notification_prefs(user)
    if not prefs.get("daily_briefing_enabled", True):
        return False
    local = user_local_now(user, now=now)
    target = parse_hhmm(prefs.get("daily_briefing_time"), "08:00")
    start = target.hour * 60 + target.minute
    current = local.hour * 60 + local.minute
    return start <= current < start + window_minutes
