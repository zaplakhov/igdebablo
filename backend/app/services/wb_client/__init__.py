"""
Модуль клиента Wildberries API (backward compatibility wrapper)

Этот модуль обеспечивает обратную совместимость с существующим кодом.

В новых проектах рекомендуется использовать специализированные модули напрямую:
- app.services.wb_client.base_client - базовый клиент и утилиты
- app.services.wb_client.sales_api - API продаж
- app.services.wb_client.financial_reports - финансовые отчеты
- app.services.wb_client.advertising_api - API рекламы
"""
from app.services.wb_client.base_client import WildberriesClient
from app.services.wb_client.base_client import is_test_token, build_tls_context

__all__ = ["WildberriesClient", "is_test_token", "build_tls_context"]
