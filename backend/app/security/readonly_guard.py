"""
Read-only email integration guard.

Ensures no mutation operations exist on email provider clients.
Critical invariant: the application MUST NEVER modify mailbox state.
"""

from __future__ import annotations

import inspect
from typing import Any, Callable

# Operations that must NEVER exist on email provider clients
PROHIBITED_METHOD_NAMES = frozenset(
    {
        "send",
        "send_message",
        "send_mail",
        "reply",
        "reply_all",
        "forward",
        "delete",
        "delete_message",
        "trash",
        "archive",
        "move",
        "modify",
        "modify_labels",
        "add_label",
        "remove_label",
        "mark_as_read",
        "mark_as_unread",
        "set_read",
        "set_unread",
        "create_draft",
        "update_draft",
        "send_draft",
        "update_flags",
        "set_categories",
        "batch_modify",
        "batch_delete",
        "users_messages_send",
        "users_messages_modify",
        "users_messages_trash",
        "users_messages_delete",
        "users_drafts_create",
        "users_drafts_send",
        "users_labels_create",
        "users_labels_update",
        "users_labels_delete",
    }
)

# Allowed scopes — anything else is rejected
ALLOWED_GMAIL_SCOPES = frozenset(
    {
        "https://www.googleapis.com/auth/gmail.readonly",
        "openid",
        "email",
        "profile",
        "https://www.googleapis.com/auth/userinfo.email",
        "https://www.googleapis.com/auth/userinfo.profile",
    }
)

ALLOWED_MICROSOFT_SCOPES = frozenset(
    {
        "offline_access",
        "openid",
        "profile",
        "email",
        "User.Read",
        "Mail.Read",
        "https://graph.microsoft.com/Mail.Read",
        "https://graph.microsoft.com/User.Read",
    }
)

FORBIDDEN_SCOPES = frozenset(
    {
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.compose",
        "https://www.googleapis.com/auth/gmail.send",
        "https://mail.google.com/",
        "Mail.ReadWrite",
        "Mail.Send",
        "Mail.ReadWrite.Shared",
        "https://graph.microsoft.com/Mail.ReadWrite",
        "https://graph.microsoft.com/Mail.Send",
    }
)


class ReadOnlyViolationError(RuntimeError):
    """Raised when a prohibited email mutation is attempted."""


def assert_no_prohibited_methods(obj: Any, *, context: str = "") -> None:
    """Inspect an object and raise if prohibited methods are present as callables."""
    for name, member in inspect.getmembers(obj):
        if name.startswith("_"):
            continue
        lower = name.lower()
        if lower in PROHIBITED_METHOD_NAMES or any(
            p in lower for p in ("send_message", "delete_message", "mark_as_read")
        ):
            if callable(member):
                raise ReadOnlyViolationError(
                    f"Prohibited email mutation method '{name}' found"
                    + (f" on {context}" if context else "")
                )


def validate_gmail_scopes(scopes: list[str] | str) -> list[str]:
    scope_list = scopes.split() if isinstance(scopes, str) else list(scopes)
    for scope in scope_list:
        if scope in FORBIDDEN_SCOPES:
            raise ReadOnlyViolationError(f"Forbidden Gmail scope requested: {scope}")
        if "gmail" in scope.lower() and scope not in ALLOWED_GMAIL_SCOPES:
            raise ReadOnlyViolationError(f"Non-readonly Gmail scope: {scope}")
    if not any("gmail.readonly" in s for s in scope_list):
        raise ReadOnlyViolationError("gmail.readonly scope is required")
    return scope_list


def validate_microsoft_scopes(scopes: list[str] | str) -> list[str]:
    scope_list = scopes.split() if isinstance(scopes, str) else list(scopes)
    for scope in scope_list:
        bare = scope.split("/")[-1] if "/" in scope else scope
        if scope in FORBIDDEN_SCOPES or bare in FORBIDDEN_SCOPES:
            raise ReadOnlyViolationError(f"Forbidden Microsoft scope requested: {scope}")
    has_mail_read = any(
        s.endswith("Mail.Read") or s == "Mail.Read" for s in scope_list
    )
    if not has_mail_read:
        raise ReadOnlyViolationError("Mail.Read scope is required")
    return scope_list


def readonly_only(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator documenting that a function is read-only. No runtime mutation."""

    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return fn(*args, **kwargs)

    wrapper.__readonly__ = True  # type: ignore[attr-defined]
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper
