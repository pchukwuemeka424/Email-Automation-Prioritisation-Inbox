"""Multi-user mailbox ownership and user stub helpers."""

from bson import ObjectId

from app.services.auth_service import empty_telegram, empty_whatsapp
from app.services.google_auth_service import MailboxOwnedError


def test_empty_messaging_stubs_omit_link_codes():
    """Null link_code values collide on unique indexes — stubs must omit them."""
    tg = empty_telegram()
    wa = empty_whatsapp()
    assert "link_code" not in tg
    assert "link_code_expires" not in tg
    assert "link_code" not in wa
    assert "link_code_expires" not in wa
    assert tg["linked"] is False
    assert wa["linked"] is False


def test_mailbox_owned_error_message():
    err = MailboxOwnedError("taken")
    assert "taken" in str(err)
    assert isinstance(err, ValueError)


def test_user_ids_are_distinct_object_ids():
    a = ObjectId()
    b = ObjectId()
    assert a != b
