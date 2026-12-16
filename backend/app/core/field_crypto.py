"""Encrypt email bodies and summaries at rest. Legacy plaintext still reads."""

from __future__ import annotations

from app.core.security import decrypt_token, encrypt_token

_PREFIX = "enc:v1:"
EMAIL_SECRET_FIELDS = ("body_text", "body_html_sanitized", "snippet", "ai_summary")


def encrypt_field(value: str | None) -> str | None:
    if value is None:
        return None
    if value == "":
        return ""
    if isinstance(value, str) and value.startswith(_PREFIX):
        return value
    return _PREFIX + encrypt_token(value)


def decrypt_field(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    if not value.startswith(_PREFIX):
        return value
    try:
        return decrypt_token(value[len(_PREFIX) :])
    except ValueError:
        return value


def encrypt_email_secrets(doc: dict) -> dict:
    out = dict(doc)
    for field in EMAIL_SECRET_FIELDS:
        if field in out:
            out[field] = encrypt_field(out.get(field))
    return out


def decrypt_email_doc(doc: dict | None) -> dict | None:
    if not doc:
        return doc
    out = dict(doc)
    for field in EMAIL_SECRET_FIELDS:
        if field in out:
            out[field] = decrypt_field(out.get(field))
    return out
