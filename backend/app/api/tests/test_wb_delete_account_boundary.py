from pathlib import Path


def test_delete_route_calls_service() -> None:
    root = Path(__file__).resolve().parents[4]
    code = (root / "backend" / "app" / "api" / "wb" / "accounts.py").read_text(encoding="utf-8")

    assert "WBAccountsService.delete_account(db, current_user.id, account_id)" in code
    assert "@router.delete(\"/accounts/{account_id}\"" in code
