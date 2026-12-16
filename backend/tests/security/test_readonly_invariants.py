"""
Critical invariant tests: prohibited email operations must be impossible.
"""

import ast
import inspect
from pathlib import Path

import pytest

from app.integrations.gmail_client import GmailReadOnlyClient
from app.integrations.outlook_client import OutlookReadOnlyClient
from app.security.readonly_guard import (
    FORBIDDEN_SCOPES,
    PROHIBITED_METHOD_NAMES,
    ReadOnlyViolationError,
    assert_no_prohibited_methods,
    validate_gmail_scopes,
    validate_microsoft_scopes,
)


def test_gmail_scopes_require_readonly():
    validate_gmail_scopes(["https://www.googleapis.com/auth/gmail.readonly"])


def test_gmail_modify_scope_rejected():
    with pytest.raises(ReadOnlyViolationError):
        validate_gmail_scopes(["https://www.googleapis.com/auth/gmail.modify"])


def test_gmail_send_scope_rejected():
    with pytest.raises(ReadOnlyViolationError):
        validate_gmail_scopes(["https://www.googleapis.com/auth/gmail.send"])


def test_microsoft_mail_readwrite_rejected():
    with pytest.raises(ReadOnlyViolationError):
        validate_microsoft_scopes(["Mail.ReadWrite", "offline_access", "User.Read"])


def test_microsoft_mail_send_rejected():
    with pytest.raises(ReadOnlyViolationError):
        validate_microsoft_scopes(["Mail.Send", "Mail.Read"])


def test_microsoft_mail_read_ok():
    validate_microsoft_scopes(["offline_access", "User.Read", "Mail.Read"])


def test_gmail_client_has_no_prohibited_methods():
    # Instantiate without network — credentials object only
    client = GmailReadOnlyClient.__new__(GmailReadOnlyClient)
    # Bind empty attrs used by assert
    for name, member in inspect.getmembers(GmailReadOnlyClient):
        if callable(member) and not name.startswith("_"):
            lower = name.lower()
            assert lower not in PROHIBITED_METHOD_NAMES
            assert "send_message" not in lower
            assert "delete_message" not in lower
            assert "mark_as_read" not in lower


def test_outlook_client_has_no_prohibited_methods():
    for name, member in inspect.getmembers(OutlookReadOnlyClient):
        if callable(member) and not name.startswith("_"):
            lower = name.lower()
            assert lower not in PROHIBITED_METHOD_NAMES


def test_outlook_blocks_mutation_paths():
    client = OutlookReadOnlyClient.__new__(OutlookReadOnlyClient)
    client._access_token = "x"
    client._refresh_token = None

    async def run():
        with pytest.raises(PermissionError):
            await client._request("POST", "/me/sendMail", json_body={})

    import asyncio

    asyncio.run(run())


def test_forbidden_scopes_list_comprehensive():
    assert "https://www.googleapis.com/auth/gmail.modify" in FORBIDDEN_SCOPES
    assert "Mail.Send" in FORBIDDEN_SCOPES
    assert "Mail.ReadWrite" in FORBIDDEN_SCOPES


def test_no_mutation_endpoints_in_api_routes():
    """Scan route modules for email mutation path segments (exclude invariant docs)."""
    routes_dir = Path(__file__).resolve().parents[2] / "app" / "api" / "routes"
    banned = [
        "sendMail",
        "create_draft",
        "/forward",
        "gmail.modify",
    ]
    # Patterns that indicate real mutation handlers (not documentation strings)
    mutation_handlers = [
        "def send_",
        "def delete_message",
        "def mark_as_read(",
        "def create_draft(",
    ]
    for path in routes_dir.glob("*.py"):
        if path.name == "health.py":
            continue
        source = path.read_text()
        for token in banned:
            assert token not in source, f"{token} found in {path.name}"
        assert "sendMail" not in source
        assert "create_draft" not in source
        for token in mutation_handlers:
            assert token not in source, f"{token} found in {path.name}"


def test_action_completion_docstring_guarantees_no_mailbox_write():
    from app.api.routes import actions as actions_mod

    source = inspect.getsource(actions_mod.update_action)
    assert "NEVER modifies the original email" in source or "ONLY updates MongoDB" in source
