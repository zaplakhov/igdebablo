# backend/app/utils/log_redaction.py

from __future__ import annotations

from typing import Any


SENSITIVE_KEYS = {"token", "api_key", "authorization", "password", "secret", "jwt"}


def _mask(raw: str) -> str:
    if len(raw) <= 8:
        return "***"
    return f"{raw[:4]}***{raw[-4:]}"


def redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if key.lower() in SENSITIVE_KEYS:
                result[key] = _mask(str(item))
            else:
                result[key] = redact_value(item)
        return result
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    return value
