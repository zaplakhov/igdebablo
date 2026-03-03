# backend/tests/test_security_config.py

import pytest

from app.utils.security import SecurityConfigError, validate_security_settings


def test_rejects_placeholder_jwt_secret_in_production():
    settings_map = {
        "DEBUG": False,
        "JWT_SECRET": "your-secret-key-change-in-production",
        "ENCRYPTION_KEY": "abc",
    }

    with pytest.raises(SecurityConfigError, match="JWT_SECRET"):
        validate_security_settings(settings_map)


def test_requires_encryption_key_in_production():
    settings_map = {
        "DEBUG": False,
        "JWT_SECRET": "strong-secret-value-123456789",
        "ENCRYPTION_KEY": "",
    }

    with pytest.raises(SecurityConfigError, match="ENCRYPTION_KEY"):
        validate_security_settings(settings_map)
