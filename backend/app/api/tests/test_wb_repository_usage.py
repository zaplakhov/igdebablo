# backend/app/api/tests/test_wb_repository_usage.py

from pathlib import Path


def test_wb_accounts_service_uses_repository() -> None:
    """Проверить, что WB accounts слой использует WBRepository."""
    root = Path(__file__).resolve().parents[3]
    code = (root / "app" / "services" / "wb_accounts_service.py").read_text(encoding="utf-8")
    assert "from app.repositories.wb_repository import WBRepository" in code
