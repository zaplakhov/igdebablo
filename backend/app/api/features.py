"""
API endpoint для управления feature flags (admin only)
"""
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Optional, Dict, Any
from datetime import datetime
import structlog

from app.models.user import User
from app.api.dependencies import get_current_admin_user
from app.features import (
    FeatureFlagName,
    is_enabled,
    get_rollout_percentage,
    FeatureFlagMetrics,
)
from app.features.config import feature_flag_config

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["Feature Flags (Admin)"])


@router.get("/flags")
async def list_feature_flags(
    current_user: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """
    Возвращает текущее состояние всех feature flags.

    Требуется права admin.
    """
    flags = [
        {
            "name": FeatureFlagName.WB_ADAPTER_V2.value,
            "rollout_percentage": get_rollout_percentage(FeatureFlagName.WB_ADAPTER_V2),
            "whitelist": feature_flag_config.wb_adapter_v2_whitelist_list,
            "force_enable": feature_flag_config.WB_ADAPTER_V2_FORCE_ENABLE,
            "description": "Новый WildberriesAdapter с retry/backoff/rate-limit",
        },
        {
            "name": FeatureFlagName.SYNC_IDEMPOTENT_V2.value,
            "rollout_percentage": get_rollout_percentage(
                FeatureFlagName.SYNC_IDEMPOTENT_V2
            ),
            "whitelist": feature_flag_config.sync_idempotent_v2_whitelist_list,
            "force_enable": feature_flag_config.SYNC_IDEMPOTENT_V2_FORCE_ENABLE,
            "description": "Идемпотентность sync-задач и distributed lock",
        },
        {
            "name": FeatureFlagName.ENDPOINT_SERVICE_V2.value,
            "rollout_percentage": get_rollout_percentage(
                FeatureFlagName.ENDPOINT_SERVICE_V2
            ),
            "whitelist": feature_flag_config.endpoint_service_v2_whitelist_list,
            "force_enable": feature_flag_config.ENDPOINT_SERVICE_V2_FORCE_ENABLE,
            "description": "Новые endpoint с сервисным слоем (transport orchestration)",
        },
    ]

    return {
        "flags": flags,
        "last_updated": datetime.utcnow().isoformat(),
    }


@router.get("/flags/{flag_name}")
async def get_flag_status(
    flag_name: str,
    current_user: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """
    Возвращает статус конкретного feature flag.

    Требуется права admin.
    """
    try:
        flag_enum = FeatureFlagName(flag_name)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag not found: {flag_name}",
        )

    rollout_pct = get_rollout_percentage(flag_enum)

    flag_info = {
        "name": flag_enum.value,
        "rollout_percentage": rollout_pct,
        "enabled_percentage": rollout_pct,
        "whitelist": [],
        "force_enable": False,
        "description": "",
    }

    if flag_enum == FeatureFlagName.WB_ADAPTER_V2:
        flag_info["whitelist"] = feature_flag_config.wb_adapter_v2_whitelist_list
        flag_info["force_enable"] = feature_flag_config.WB_ADAPTER_V2_FORCE_ENABLE
        flag_info["description"] = "Новый WildberriesAdapter с retry/backoff/rate-limit"
    elif flag_enum == FeatureFlagName.SYNC_IDEMPOTENT_V2:
        flag_info["whitelist"] = feature_flag_config.sync_idempotent_v2_whitelist_list
        flag_info["force_enable"] = feature_flag_config.SYNC_IDEMPOTENT_V2_FORCE_ENABLE
        flag_info["description"] = "Идемпотентность sync-задач и distributed lock"
    elif flag_enum == FeatureFlagName.ENDPOINT_SERVICE_V2:
        flag_info["whitelist"] = feature_flag_config.endpoint_service_v2_whitelist_list
        flag_info["force_enable"] = feature_flag_config.ENDPOINT_SERVICE_V2_FORCE_ENABLE
        flag_info[
            "description"
        ] = "Новые endpoint с сервисным слоем (transport orchestration)"

    return flag_info


@router.get("/flags/{flag_name}/check")
async def check_flag_for_user(
    flag_name: str,
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """
    Проверяет, включен ли feature flag для конкретного пользователя.

    Требуется права admin.
    """
    try:
        flag_enum = FeatureFlagName(flag_name)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag not found: {flag_name}",
        )

    is_flag_enabled = is_enabled(flag_enum, user_id)
    rollout_pct = get_rollout_percentage(flag_enum)

    return {
        "flag_name": flag_enum.value,
        "user_id": user_id,
        "is_enabled": is_flag_enabled,
        "rollout_percentage": rollout_pct,
    }


@router.get("/metrics")
async def get_feature_flags_metrics(
    flag_name: Optional[str] = None,
    hours: int = 24,
    current_user: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """
    Возвращает метрики feature flags за указанный период.

    Требуется права admin.

    Query params:
        - flag_name: Фильтр по имени флага (опционально)
        - hours: Период в часах (по умолчанию 24)
    """
    try:
        flag_enum = FeatureFlagName(flag_name) if flag_name else None
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid feature flag name: {flag_name}",
        )

    if hours < 1 or hours > 168:  # max 7 days
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hours must be between 1 and 168",
        )

    summary = FeatureFlagMetrics.get_metrics_summary(flag_enum, hours)

    return {
        "flag_name": flag_name if flag_name else "all",
        "period_hours": hours,
        "metrics": summary,
    }


@router.get("/rollout/playbook")
async def get_rollout_playbook(
    current_user: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """
    Возвращает playbook для постепенного rollout feature flags.

    Требуется права admin.
    """
    playbook = {
        "rollout_strategy": {
            "phases": [
                {
                    "phase": "dark",
                    "percentage": 0,
                    "description": "Флаг выключен, старый код используется",
                    "duration": "1-2 дня мониторинга",
                    "actions": [
                        "Убедиться, что старый путь работает стабильно",
                        "Подготовить метрики baseline",
                        "Проверить алерты и мониторинг",
                    ],
                },
                {
                    "phase": "whitelist",
                    "percentage": 0,
                    "description": "Только для whitelist пользователей (тестеры, команда)",
                    "duration": "1-2 дня",
                    "actions": [
                        "Добавить test users в whitelist через env",
                        "Мониторить логи новых путей",
                        "Проверить идемпотентность и lock",
                        "Собрать feedback от команды",
                    ],
                },
                {
                    "phase": "10%",
                    "percentage": 10,
                    "description": "10% пользователей получают новый путь",
                    "duration": "1 день",
                    "actions": [
                        "Установить ROLLOUT_PERCENT=10",
                        "Мониторить метрики ошибок, дубли, lock contention",
                        "Проверить retry success rate",
                        "Быстро откатиться если error rate > baseline + 5%",
                    ],
                },
                {
                    "phase": "50%",
                    "percentage": 50,
                    "description": "50% пользователей получают новый путь",
                    "duration": "1-2 дня",
                    "actions": [
                        "Установить ROLLOUT_PERCENT=50",
                        "Мониторить нагрузку и производительность",
                        "Проверить отсутствие регрессий",
                        "Готовить план cleanup legacy path",
                    ],
                },
                {
                    "phase": "100%",
                    "percentage": 100,
                    "description": "Все пользователи получают новый путь",
                    "duration": "1-2 недели мониторинга",
                    "actions": [
                        "Установить ROLLOUT_PERCENT=100",
                        "Мониторить стабильность на полном трафике",
                        "Выполнить cleanup legacy path после стабильной работы",
                        "Обновить документацию",
                    ],
                },
            ],
        },
        "rollback_playbook": {
            "trigger_conditions": [
                "Error rate > baseline + 5% на новом пути",
                "Много duplicate detections (> 10% от sync операций)",
                "High lock contention (> 50 wait events/min)",
                "User complaints или regressions",
                "Retry success rate < 80%",
            ],
            "actions": [
                "Установить ROLLOUT_PERCENT=0 (мгновенный rollback)",
                "Или удалить whitelist пользователей",
                "Или установить FORCE_ENABLE=False",
                "Проанализировать логи и метрики для root cause",
                "Исправить проблему и начать rollout с whitelist",
            ],
        },
        "monitoring": {
            "key_metrics": [
                "flag_checks_total",
                "flag_enabled_count",
                "flag_usage_success_rate",
                "rollbacks_count",
                "duplicates_count",
                "lock_contentions_count",
                "retry_success_rate",
            ],
            "alerting": [
                "Уведомление при rollback_count > 0",
                "Уведомление при duplicates_count > threshold",
                "Уведомление при lock_contentions_count > threshold",
                "Уведомление при retry_success_rate < threshold",
            ],
        },
    }

    return playbook
