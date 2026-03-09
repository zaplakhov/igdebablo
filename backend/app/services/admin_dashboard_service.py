"""
Module: admin_dashboard_service
Role: Агрегация operational summary для admin control center
Source of Truth: backend/app/services/admin_dashboard_service.py

Uses:
  app.models.user:User: true
  app.models.wb_account:WBAccount: true
  app.models.sync_task:SyncTask: true
  app.models.sales_data:SalesData: true
  app.models.order_data:OrderData: true
  app.schemas.admin_dashboard:AdminDashboardResponse: true
  app.utils.cache:get_cache_stats: true
  app.features:FeatureFlagName: true
  app.features:get_rollout_percentage: true
  app.features.config:feature_flag_config: true

Used by:
  backend/app/api/admin_dashboard.py:get_admin_dashboard_summary: true
  backend/app/api/tests/test_admin_dashboard_contract.py:test_admin_dashboard_degraded_sections: true
  backend/tests/integration/test_admin_dashboard.py:test_database_size_fallback_returns_unknown: true

Glossary: ai/features/TECH-022-2026-03-09-rf-admin-control-center-monitoring-and-user-management.md
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import distinct, func, text
from sqlalchemy.orm import Session

from app.features import FeatureFlagName, get_rollout_percentage
from app.features.config import feature_flag_config
from app.models.order_data import OrderData
from app.models.sales_data import SalesData
from app.models.sync_task import SyncTask
from app.models.user import User, UserGroup
from app.models.wb_account import WBAccount
from app.schemas.admin_dashboard import (
    AdminDashboardResponse,
    AdminDashboardSummary,
    AdminDataMetrics,
    AdminDegradedSection,
    AdminFeatureFlagsSummary,
    AdminHealthCheck,
    AdminHealthSection,
    AdminSyncMetrics,
    AdminUserMetrics,
    DashboardStatus,
)
from app.utils.cache import get_cache_stats


STATUS_PRIORITY: dict[DashboardStatus, int] = {
    "healthy": 0,
    "warning": 1,
    "unknown": 2,
    "critical": 3,
}


class AdminDashboardService:
    """Сервис агрегации admin dashboard summary."""

    @classmethod
    def get_summary(cls, db: Session) -> AdminDashboardResponse:
        generated_at = cls._iso_now()
        degraded_sections: list[AdminDegradedSection] = []

        user_metrics = cls._build_user_metrics(db)
        health = cls._build_health_section(db, generated_at, degraded_sections)
        data_metrics = cls._build_data_metrics(db, degraded_sections)
        sync_metrics = cls._build_sync_metrics(db)
        feature_flags = cls._build_feature_flags_summary(degraded_sections, generated_at)

        statuses: list[DashboardStatus] = [
            health.api.status,
            health.database.status,
            health.cache.status,
            feature_flags.status,
            *[section.status for section in degraded_sections],
        ]
        overall_status = cls._worst_status(statuses)
        critical_count = sum(1 for status in statuses if status == "critical")
        warning_count = sum(1 for status in statuses if status == "warning")

        summary = AdminDashboardSummary(
            critical_count=critical_count,
            warning_count=warning_count,
            degraded_sections_count=len(degraded_sections),
            admin_users_count=user_metrics.admin_users,
        )

        return AdminDashboardResponse(
            generated_at=generated_at,
            overall_status=overall_status,
            summary=summary,
            health=health,
            user_metrics=user_metrics,
            data_metrics=data_metrics,
            sync_metrics=sync_metrics,
            feature_flags=feature_flags,
            degraded_sections=degraded_sections,
        )

    @staticmethod
    def _iso_now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @classmethod
    def _build_user_metrics(cls, db: Session) -> AdminUserMetrics:
        total_users = db.query(func.count(User.id)).scalar() or 0
        active_users = db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar() or 0
        blocked_users = db.query(func.count(User.id)).filter(User.is_active.is_(False)).scalar() or 0
        admin_users = (
            db.query(func.count(User.id))
            .filter(User.user_group == UserGroup.ADMIN)
            .scalar()
            or 0
        )
        onboarding_pending_users = (
            db.query(func.count(User.id)).filter(User.onboarding_completed.is_(False)).scalar() or 0
        )

        return AdminUserMetrics(
            total_users=total_users,
            active_users=active_users,
            blocked_users=blocked_users,
            admin_users=admin_users,
            onboarding_pending_users=onboarding_pending_users,
        )

    @classmethod
    def _build_health_section(
        cls,
        db: Session,
        checked_at: str,
        degraded_sections: list[AdminDegradedSection],
    ) -> AdminHealthSection:
        api_health = AdminHealthCheck(
            status="healthy",
            label="API",
            detail="Admin dashboard summary is available",
            checked_at=checked_at,
        )

        try:
            db.execute(text("SELECT 1"))
            database_health = AdminHealthCheck(
                status="healthy",
                label="Database",
                detail="Primary database is reachable",
                checked_at=checked_at,
            )
        except Exception:
            database_health = AdminHealthCheck(
                status="critical",
                label="Database",
                detail="Primary database health check failed",
                checked_at=checked_at,
            )
            raise

        try:
            cache_stats = get_cache_stats()
            redis_connected = bool(cache_stats.get("redis_connected"))
            cache_health = AdminHealthCheck(
                status="healthy" if redis_connected else "warning",
                label="Cache",
                detail=(
                    f"Redis memory: {cache_stats.get('redis_memory_used', 'unknown')}"
                    if redis_connected
                    else cache_stats.get("redis_error") or "Redis unavailable, using fallback cache"
                ),
                checked_at=checked_at,
            )
            if not redis_connected:
                degraded_sections.append(
                    AdminDegradedSection(
                        section="cache",
                        status="warning",
                        message=cache_health.detail or "Redis unavailable",
                    )
                )
        except Exception:
            cache_health = AdminHealthCheck(
                status="warning",
                label="Cache",
                detail="Cache metrics unavailable, using fallback cache",
                checked_at=checked_at,
            )
            degraded_sections.append(
                AdminDegradedSection(
                    section="cache",
                    status="warning",
                    message="Cache metrics unavailable, using fallback cache",
                )
            )

        return AdminHealthSection(api=api_health, database=database_health, cache=cache_health)

    @classmethod
    def _build_data_metrics(
        cls,
        db: Session,
        degraded_sections: list[AdminDegradedSection],
    ) -> AdminDataMetrics:
        database_size_bytes: int | None = None
        database_size_human = "unknown"

        try:
            database_size_bytes = cls._get_database_size_bytes(db)
            if database_size_bytes is not None:
                database_size_human = cls._format_bytes(database_size_bytes)
        except Exception:
            degraded_sections.append(
                AdminDegradedSection(
                    section="database_size",
                    status="warning",
                    message="Database size unavailable in current environment",
                )
            )

        wb_accounts_total = db.query(func.count(WBAccount.id)).scalar() or 0
        wb_accounts_active = db.query(func.count(WBAccount.id)).filter(WBAccount.is_active.is_(True)).scalar() or 0
        sales_rows_total = db.query(func.count(SalesData.id)).scalar() or 0
        orders_rows_total = db.query(func.count(OrderData.id)).scalar() or 0

        return AdminDataMetrics(
            database_size_bytes=database_size_bytes,
            database_size_human=database_size_human,
            wb_accounts_total=wb_accounts_total,
            wb_accounts_active=wb_accounts_active,
            sales_rows_total=sales_rows_total,
            orders_rows_total=orders_rows_total,
        )

    @staticmethod
    def _get_database_size_bytes(db: Session) -> int | None:
        dialect_name = db.bind.dialect.name if db.bind is not None else ""
        if dialect_name != "postgresql":
            return None

        result = db.execute(text("SELECT pg_database_size(current_database())"))
        value = result.scalar()
        return int(value) if value is not None else None

    @classmethod
    def _build_sync_metrics(cls, db: Session) -> AdminSyncMetrics:
        pending_tasks = db.query(func.count(SyncTask.id)).filter(SyncTask.status == "pending").scalar() or 0
        running_tasks = db.query(func.count(SyncTask.id)).filter(SyncTask.status == "running").scalar() or 0
        failed_tasks = db.query(func.count(SyncTask.id)).filter(SyncTask.status == "failed").scalar() or 0
        completed_today = (
            db.query(func.count(SyncTask.id))
            .filter(SyncTask.status == "completed")
            .filter(func.date(SyncTask.completed_at) == func.current_date())
            .scalar()
            or 0
        )
        connected_wb_users = (
            db.query(func.count(distinct(WBAccount.user_id)))
            .filter(WBAccount.is_active.is_(True))
            .scalar()
            or 0
        )

        return AdminSyncMetrics(
            pending_tasks=pending_tasks,
            running_tasks=running_tasks,
            failed_tasks=failed_tasks,
            completed_today=completed_today,
            connected_wb_users=connected_wb_users,
        )

    @classmethod
    def _build_feature_flags_summary(
        cls,
        degraded_sections: list[AdminDegradedSection],
        generated_at: str,
    ) -> AdminFeatureFlagsSummary:
        try:
            flags = [
                {
                    "rollout": get_rollout_percentage(FeatureFlagName.WB_ADAPTER_V2),
                    "force": feature_flag_config.WB_ADAPTER_V2_FORCE_ENABLE,
                },
                {
                    "rollout": get_rollout_percentage(FeatureFlagName.SYNC_IDEMPOTENT_V2),
                    "force": feature_flag_config.SYNC_IDEMPOTENT_V2_FORCE_ENABLE,
                },
                {
                    "rollout": get_rollout_percentage(FeatureFlagName.ENDPOINT_SERVICE_V2),
                    "force": feature_flag_config.ENDPOINT_SERVICE_V2_FORCE_ENABLE,
                },
            ]
            force_enabled_flags = sum(1 for flag in flags if flag["force"])
            partial_rollout_flags = sum(1 for flag in flags if 0 < flag["rollout"] < 100)
            status: DashboardStatus = "healthy"
            if force_enabled_flags > 0 or partial_rollout_flags > 0:
                status = "warning"

            return AdminFeatureFlagsSummary(
                status=status,
                total_flags=len(flags),
                force_enabled_flags=force_enabled_flags,
                partial_rollout_flags=partial_rollout_flags,
                last_updated=generated_at,
            )
        except Exception:
            degraded_sections.append(
                AdminDegradedSection(
                    section="feature_flags",
                    status="warning",
                    message="Feature flag summary unavailable",
                )
            )
            return AdminFeatureFlagsSummary(
                status="unknown",
                total_flags=0,
                force_enabled_flags=0,
                partial_rollout_flags=0,
                last_updated=None,
            )

    @classmethod
    def _worst_status(cls, statuses: list[DashboardStatus]) -> DashboardStatus:
        if not statuses:
            return "unknown"
        return max(statuses, key=lambda status: STATUS_PRIORITY[status])

    @staticmethod
    def _format_bytes(size_bytes: int) -> str:
        units = ["B", "KB", "MB", "GB", "TB"]
        value = float(size_bytes)
        unit_index = 0

        while value >= 1024 and unit_index < len(units) - 1:
            value /= 1024
            unit_index += 1

        if unit_index == 0:
            return f"{int(value)} {units[unit_index]}"
        return f"{value:.1f} {units[unit_index]}"
