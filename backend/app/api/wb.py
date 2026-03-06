"""
API роуты для работы с Wildberries (backward compatibility wrapper)

Этот файл обеспечивает обратную совместимость с существующим кодом.

Новые проекты должны напрямую использовать модули из app.api.wb:
- app.api.wb.accounts - управление аккаунтами
- app.api.wb.sync - синхронизация
- app.api.wb.sales - данные о продажах и KPI
- app.api.wb.commissions - справочник комиссий
- app.api.wb.admin - admin endpoints
"""
from app.api.wb import router

__all__ = ["router"]
