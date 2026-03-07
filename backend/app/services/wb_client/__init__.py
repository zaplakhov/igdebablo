"""Обертка обратной совместимости для клиента Wildberries API."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


_legacy_module_path = Path(__file__).resolve().parent.parent / "wb_client.py"
_legacy_spec = spec_from_file_location("app.services._wb_client_legacy", _legacy_module_path)

if _legacy_spec is None or _legacy_spec.loader is None:
    raise ImportError(f"Не удалось загрузить legacy wb_client module: {_legacy_module_path}")

_legacy_module = module_from_spec(_legacy_spec)
_legacy_spec.loader.exec_module(_legacy_module)

WildberriesClient = _legacy_module.WildberriesClient
is_test_token = _legacy_module.is_test_token
build_tls_context = _legacy_module.build_tls_context

__all__ = ["WildberriesClient", "is_test_token", "build_tls_context"]
