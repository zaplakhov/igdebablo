from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def test_wb_legacy_sync_surface_is_removed() -> None:
    """Старые WB sync entrypoints не должны возвращаться в кодовую базу."""
    assert not (PROJECT_ROOT / "backend/app/api/wb.py").exists()
    assert not (PROJECT_ROOT / "backend/app/services/wb_service.py").exists()
    assert not (PROJECT_ROOT / "backend/app/services/wb_client/__init__.py").exists()

    wb_schema = (PROJECT_ROOT / "backend/app/schemas/wb.py").read_text(encoding="utf-8")
    assert "class SyncRequest" not in wb_schema

    frontend_api = (PROJECT_ROOT / "src/lib/api.ts").read_text(encoding="utf-8")
    assert "async sync(" not in frontend_api
    assert "'/api/wb/sync'" not in frontend_api

    wb_client = (PROJECT_ROOT / "backend/app/services/wb_client.py").read_text(encoding="utf-8")
    assert "def get_sales_from_report" not in wb_client
    assert "def get_report_detail_by_period" not in wb_client
    assert "Deprecated wrapper" not in wb_client
