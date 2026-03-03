# backend/tests/test_security_config.py

import pytest
import os
from pathlib import Path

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


def test_startup_guard_raises_on_insecure_settings(monkeypatch):
    # Устанавливаем валидные секреты для загрузки модулей
    monkeypatch.setenv("JWT_SECRET", "test-secret-for-loading")
    monkeypatch.setenv("ENCRYPTION_KEY", "test-key-for-loading")

    # Импортируем после установки env переменных
    from app.main import run_security_startup_checks

    # Теперь меняем на небезопасные значения для проверки
    monkeypatch.setattr("app.config.settings.DEBUG", False)
    monkeypatch.setattr("app.config.settings.JWT_SECRET", "changeme")
    monkeypatch.setattr("app.config.settings.ENCRYPTION_KEY", "")

    with pytest.raises(SecurityConfigError):
        run_security_startup_checks()


def test_security_baseline_workflow_exists():
    # Проверяем наличие workflow файла (путь относительно корня проекта)
    workflow = Path(__file__).parent.parent.parent / ".github" / "workflows" / "security-baseline.yml"
    assert workflow.exists(), "security-baseline workflow is required"
