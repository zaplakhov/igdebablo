from pathlib import Path


def test_api_client_imports_contract_types() -> None:
    root = Path(__file__).resolve().parents[4]
    api_client = (root / "src" / "lib" / "api.ts").read_text(encoding="utf-8")

    assert "@/types/api-contract" in api_client
    assert "export interface User" not in api_client
