"""Workspace access helpers and TOTP."""

from app.core.field_crypto import decrypt_field, encrypt_field
from app.core.totp import generate_totp_secret, totp_code, verify_totp
from app.services.conversation_status import infer_thread_state
from app.services.priority_scoring import calculate_priority
from app.models.enums import Classification
from app.schemas.ai import AIClassificationResult


def test_encrypt_roundtrip_and_legacy_plaintext():
    cipher = encrypt_field("hello body")
    assert cipher and cipher.startswith("enc:v1:")
    assert decrypt_field(cipher) == "hello body"
    assert decrypt_field("plain") == "plain"


def test_totp_roundtrip():
    secret = generate_totp_secret()
    code = totp_code(secret)
    assert verify_totp(secret, code)
    assert not verify_totp(secret, "000000")


def test_waiting_on_exec_for_reply():
    state = infer_thread_state(
        outstanding_actions=[{"status": "pending", "action_type": "REPLY_REQUIRED"}],
        requires_action=True,
        action_type="REPLY_REQUIRED",
    )
    assert state["status"] == "waiting"
    assert state["waiting_on"] == "exec"


def test_suggested_resolved_when_no_open_work():
    state = infer_thread_state(
        outstanding_actions=[],
        requires_action=False,
        action_type=None,
    )
    assert state["suggested_status"] == "resolved"


def test_not_important_correction_zeros_score():
    ai = AIClassificationResult(
        category=Classification.HIGH,
        priority_score=80,
        requires_action=True,
        summary="x",
        reasoning=["r"],
        confidence=0.9,
    )
    result = calculate_priority(ai, correction_not_important=True)
    assert result.final_score == 0
    assert result.category == Classification.UNIMPORTANT
