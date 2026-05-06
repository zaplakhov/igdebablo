"""
API роуты для работы с Wildberries (backward compatibility wrapper)

Этот модуль обеспечивает обратную совместимость с существующим кодом.

В новых проектах рекомендуется использовать специализированные модули напрямую:
- app.api.wb.accounts - управление аккаунтами
- app.api.wb.sync - синхронизация
- app.api.wb.sales - данные о продажах и KPI
- app.api.wb.commissions - справочник комиссий
- app.api.wb.admin - admin endpoints
"""
from fastapi import APIRouter
from app.api.wb.accounts import router as accounts_router
from app.api.wb.sync import router as sync_router
from app.api.wb.sales import router as sales_router
from app.api.wb.commissions import router as commissions_router
from app.api.wb.admin import router as admin_router
from app.api.wb.audit import router as audit_router

router = APIRouter()

# Подключаем все роутеры
router.include_router(accounts_router)
router.include_router(sync_router)
router.include_router(sales_router)
router.include_router(commissions_router)
router.include_router(admin_router)
router.include_router(audit_router)

__all__ = ["router"]
