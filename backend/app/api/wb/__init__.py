"""Сборка актуальных API роутов Wildberries."""
from fastapi import APIRouter
from app.api.wb.accounts import router as accounts_router
from app.api.wb.sync import router as sync_router
from app.api.wb.sales import router as sales_router
from app.api.wb.commissions import router as commissions_router
from app.api.wb.admin import router as admin_router
from app.api.wb.audit import router as audit_router

router = APIRouter()

router.include_router(accounts_router)
router.include_router(sync_router)
router.include_router(sales_router)
router.include_router(commissions_router)
router.include_router(admin_router)
router.include_router(audit_router)

__all__ = ["router"]
