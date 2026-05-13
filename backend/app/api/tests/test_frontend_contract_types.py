from pathlib import Path


def test_api_client_is_thin_facade_over_domain_modules() -> None:
    root = Path(__file__).resolve().parents[4]
    api_facade = (root / "src" / "lib" / "api.ts").read_text(encoding="utf-8")
    api_index = (root / "src" / "lib" / "api" / "index.ts").read_text(encoding="utf-8")

    assert "export * from './api/index'" in api_facade
    assert "from './auth'" in api_index
    assert "from './wildberries'" in api_index
    assert "export type * from '@/types/api-contract'" in api_index
    assert "export interface User" not in api_facade


def test_sync_task_response_includes_account_id_for_frontend_polling() -> None:
    root = Path(__file__).resolve().parents[4]
    wb_schema = (root / "backend" / "app" / "schemas" / "wb.py").read_text(encoding="utf-8")
    sync_api = (root / "backend" / "app" / "api" / "wb" / "sync.py").read_text(encoding="utf-8")

    assert "wb_account_id: int" in wb_schema
    assert "wb_account_id=task.wb_account_id" in sync_api
