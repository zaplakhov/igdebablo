# backend/tests/test_log_redaction.py

from app.utils.log_redaction import redact_value


def test_masks_authorization_header():
    payload = {"authorization": "Bearer very-secret-token"}
    redacted = redact_value(payload)
    assert "very-secret-token" not in str(redacted)
    assert "***" in str(redacted)


def test_masks_password_field():
    payload = {"password": "qwerty123"}
    redacted = redact_value(payload)
    # Mask pattern: first 4 chars + *** + last 4 chars
    assert "***" in redacted["password"]
    assert "qwer" in redacted["password"]
    assert "y123" in redacted["password"]
