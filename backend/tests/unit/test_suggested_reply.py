"""Suggested reply formatting — plain email text, never classification JSON."""

from app.services.suggested_reply import fallback_reply, normalize_reply_text


FALLBACK = "Hello,\n\nThank you for your email.\n\nBest regards"


def test_plain_email_passthrough():
    draft = "Hi Ada,\n\nThank you for sending the contract.\n\nBest regards"
    assert normalize_reply_text(draft, FALLBACK) == draft


def test_json_reply_field_extracted():
    raw = '{"reply": "Hi Ada,\\n\\nThank you for the note.\\n\\nBest regards"}'
    assert "Thank you for the note." in normalize_reply_text(raw, FALLBACK)
    assert not normalize_reply_text(raw, FALLBACK).startswith("{")


def test_classification_json_falls_back():
    raw = (
        '{"category":"HIGH","priority_score":80,"requires_action":true,'
        '"summary":"Please review the invoice.","reasoning":["r"],"confidence":0.9}'
    )
    assert normalize_reply_text(raw, FALLBACK) == FALLBACK


def test_fallback_is_plain_email():
    text = fallback_reply(
        {"subject": "Invoice 19", "sender": {"name": "Ada Lovelace", "email": "ada@example.com"}},
        {"description": "Confirm the invoice amount"},
    )
    assert text.startswith("Hi Ada,")
    assert "Invoice 19" in text
    assert "Best regards" in text
    assert "{" not in text
