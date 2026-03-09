"""
Module: admin_dashboard
Role: DTO схемы admin dashboard summary endpoint
Source of Truth: backend/app/schemas/admin_dashboard.py

Uses:
  pydantic:BaseModel: true
  pydantic:ConfigDict: true

Used by:
  backend/app/services/admin_dashboard_service.py:AdminDashboardService: true
  backend/app/api/admin_dashboard.py:get_admin_dashboard_summary: true

Glossary: ai/features/TECH-022-2026-03-09-rf-admin-control-center-monitoring-and-user-management.md
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict


DashboardStatus = Literal["healthy", "warning", "critical", "unknown"]
DegradedStatus = Literal["warning", "critical", "unknown"]


class AdminHealthCheck(BaseModel):
    status: DashboardStatus
    label: str
    detail: str | None = None
    checked_at: str


class AdminDashboardSummary(BaseModel):
    critical_count: int
    warning_count: int
    degraded_sections_count: int
    admin_users_count: int


class AdminHealthSection(BaseModel):
    api: AdminHealthCheck
    database: AdminHealthCheck
    cache: AdminHealthCheck


class AdminUserMetrics(BaseModel):
    total_users: int
    active_users: int
    blocked_users: int
    admin_users: int
    onboarding_pending_users: int


class AdminDataMetrics(BaseModel):
    database_size_bytes: int | None = None
    database_size_human: str
    wb_accounts_total: int
    wb_accounts_active: int
    sales_rows_total: int
    orders_rows_total: int


class AdminSyncMetrics(BaseModel):
    pending_tasks: int
    running_tasks: int
    failed_tasks: int
    completed_today: int
    connected_wb_users: int


class AdminFeatureFlagsSummary(BaseModel):
    status: DashboardStatus
    total_flags: int
    force_enabled_flags: int
    partial_rollout_flags: int
    last_updated: str | None = None


class AdminDegradedSection(BaseModel):
    section: str
    status: DegradedStatus
    message: str


class AdminDashboardResponse(BaseModel):
    generated_at: str
    overall_status: DashboardStatus
    summary: AdminDashboardSummary
    health: AdminHealthSection
    user_metrics: AdminUserMetrics
    data_metrics: AdminDataMetrics
    sync_metrics: AdminSyncMetrics
    feature_flags: AdminFeatureFlagsSummary
    degraded_sections: list[AdminDegradedSection]

    model_config = ConfigDict(from_attributes=True)
