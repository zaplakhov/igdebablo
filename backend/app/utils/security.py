# backend/app/utils/security.py

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


class SecurityConfigError(ValueError):
    """Ошибка небезопасной конфигурации приложения."""


FORBIDDEN_SECRET_VALUES = {
    "",
    "changeme",
    "change-me",
    "secret",
    "your-secret-key-change-in-production",
}


@dataclass(frozen=True)
class SecurityPolicy:
    required_in_production: tuple[str, ...] = ("JWT_SECRET", "ENCRYPTION_KEY")


def _is_forbidden(value: str) -> bool:
    return value.strip().lower() in FORBIDDEN_SECRET_VALUES


def validate_security_settings(settings_map: Mapping[str, object]) -> None:
    """Проверяет security policy и бросает SecurityConfigError при нарушении."""
    debug = bool(settings_map.get("DEBUG", False))
    policy = SecurityPolicy()

    if not debug:
        for key in policy.required_in_production:
            raw_value = str(settings_map.get(key, "") or "")
            if not raw_value.strip():
                raise SecurityConfigError(f"Missing required secret: {key}")
            if _is_forbidden(raw_value):
                raise SecurityConfigError(f"Forbidden secret value for: {key}")
