"""Infer conversation waiting/open/suggested-resolved from thread evidence."""

from __future__ import annotations

from typing import Any

from app.models.enums import ActionStatus, ActionType, ConversationStatus


def infer_thread_state(
    *,
    outstanding_actions: list[dict[str, Any]],
    requires_action: bool,
    action_type: str | None,
) -> dict[str, Any]:
    open_actions = [
        a
        for a in outstanding_actions
        if a.get("status") in {ActionStatus.PENDING.value, ActionStatus.IN_PROGRESS.value, None}
    ]
    types = {a.get("action_type") for a in open_actions}
    if action_type:
        types.add(action_type)

    waiting_on = None
    status = ConversationStatus.OPEN.value
    suggested_status = None

    if ActionType.FOLLOW_UP_REQUIRED.value in types:
        waiting_on = "counterpart"
        status = ConversationStatus.WAITING.value
    elif (
        ActionType.REPLY_REQUIRED.value in types
        or ActionType.APPROVAL_REQUIRED.value in types
        or ActionType.INFORMATION_REQUESTED.value in types
        or requires_action
    ):
        waiting_on = "exec"
        status = ConversationStatus.WAITING.value
    elif not open_actions:
        suggested_status = ConversationStatus.RESOLVED.value
        status = ConversationStatus.OPEN.value

    return {
        "status": status,
        "waiting_on": waiting_on,
        "suggested_status": suggested_status,
    }
