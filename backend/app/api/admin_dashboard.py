"""
Module: admin_dashboard
Role: Transport layer для admin dashboard summary
Source of Truth: backend/app/api/admin_dashboard.py

Uses:
  fastapi:APIRouter: true
  app.api.dependencies:get_current_staff_user: true
  app.services.admin_dashboard_service:AdminDashboardService: true
  app.schemas.admin_dashboard:AdminDashboardResponse: true

Used by:
  backend/app/main.py:app.include_router: true

Glossary: ai/features/TECH-022-2026-03-09-rf-admin-control-center-monitoring-and-user-management.md
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_staff_user
from app.database import get_db
from app.models.user import User
from app.schemas.admin_dashboard import AdminDashboardResponse
from app.services.admin_dashboard_service import AdminDashboardService


router = APIRouter()


@router.get("/summary", response_model=AdminDashboardResponse)
async def get_admin_dashboard_summary(
    current_user: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> AdminDashboardResponse:
    """Возвращает агрегированную admin-only summary для control center."""
    _ = current_user
    return AdminDashboardService.get_summary(db)
