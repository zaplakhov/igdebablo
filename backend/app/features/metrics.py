"""
Метрики и Observability для Feature Flags
"""
from datetime import datetime
from typing import Optional, Union
from enum import Enum
import structlog
from app.features.flags import FeatureFlagName

logger = structlog.get_logger(__name__)


class MetricType(str, Enum):
    """Типы метрик"""
    FLAG_CHECK = "flag_check"
    FLAG_USAGE = "flag_usage"
    ROLLBACK = "rollback"
    DUPLICATE_DETECTED = "duplicate_detected"
    LOCK_CONTENTION = "lock_contention"
    RETRY_SUCCESS = "retry_success"
    RETRY_FAILED = "retry_failed"


class FeatureFlagMetrics:
    """Сбор метрик для feature flags"""

    # Хранилище метрик (в production можно использовать Redis/Prometheus)
    _metrics_store: dict[str, list[dict]] = {
        "flag_checks": [],
        "flag_usage": [],
        "rollbacks": [],
        "duplicates": [],
        "lock_contentions": [],
        "retries": [],
    }

    @staticmethod
    def record_flag_check(
        flag_name: FeatureFlagName,
        user_identifier: Optional[Union[int, str]] = None,
        is_enabled: bool = False,
        rollout_percentage: Optional[int] = None,
        is_whitelisted: bool = False,
    ) -> None:
        """
        Записывает метрику проверки флага.

        Args:
            flag_name: Имя флага
            user_identifier: ID или email пользователя
            is_enabled: Результат проверки (True/False)
            rollout_percentage: Текущий процент rollout
            is_whitelisted: Находится ли пользователь в whitelist
        """
        metric = {
            "timestamp": datetime.utcnow().isoformat(),
            "flag_name": flag_name.value,
            "user_identifier": str(user_identifier) if user_identifier else "anonymous",
            "is_enabled": is_enabled,
            "rollout_percentage": rollout_percentage,
            "is_whitelisted": is_whitelisted,
        }

        FeatureFlagMetrics._metrics_store["flag_checks"].append(metric)

        # Ограничиваем размер хранилища (последние 1000 записей)
        if len(FeatureFlagMetrics._metrics_store["flag_checks"]) > 1000:
            FeatureFlagMetrics._metrics_store["flag_checks"] = (
                FeatureFlagMetrics._metrics_store["flag_checks"][-1000:]
            )

        logger.info(
            "feature_flag_check",
            **metric,
        )

    @staticmethod
    def record_flag_usage(
        flag_name: FeatureFlagName,
        user_identifier: Optional[Union[int, str]] = None,
        execution_path: str = "new",
        success: bool = True,
        error_message: Optional[str] = None,
        execution_time_ms: Optional[float] = None,
    ) -> None:
        """
        Записывает метрику использования флага (actual execution).

        Args:
            flag_name: Имя флага
            user_identifier: ID или email пользователя
            execution_path: Путь выполнения ("new" или "legacy")
            success: Успешное выполнение
            error_message: Сообщение об ошибке (если есть)
            execution_time_ms: Время выполнения в мс
        """
        metric = {
            "timestamp": datetime.utcnow().isoformat(),
            "flag_name": flag_name.value,
            "user_identifier": str(user_identifier) if user_identifier else "anonymous",
            "execution_path": execution_path,
            "success": success,
            "error_message": error_message,
            "execution_time_ms": execution_time_ms,
        }

        FeatureFlagMetrics._metrics_store["flag_usage"].append(metric)

        if len(FeatureFlagMetrics._metrics_store["flag_usage"]) > 1000:
            FeatureFlagMetrics._metrics_store["flag_usage"] = (
                FeatureFlagMetrics._metrics_store["flag_usage"][-1000:]
            )

        logger.info(
            "feature_flag_usage",
            **metric,
        )

    @staticmethod
    def record_rollback_event(
        flag_name: FeatureFlagName,
        reason: str,
        user_identifier: Optional[Union[int, str]] = None,
        error_details: Optional[str] = None,
    ) -> None:
        """
        Записывает событие rollback флага.

        Args:
            flag_name: Имя флага
            reason: Причина rollback
            user_identifier: ID или email пользователя (если применимо)
            error_details: Детали ошибки
        """
        metric = {
            "timestamp": datetime.utcnow().isoformat(),
            "flag_name": flag_name.value,
            "user_identifier": str(user_identifier) if user_identifier else "global",
            "reason": reason,
            "error_details": error_details,
        }

        FeatureFlagMetrics._metrics_store["rollbacks"].append(metric)

        if len(FeatureFlagMetrics._metrics_store["rollbacks"]) > 500:
            FeatureFlagMetrics._metrics_store["rollbacks"] = (
                FeatureFlagMetrics._metrics_store["rollbacks"][-500:]
            )

        logger.error(
            "feature_flag_rollback",
            **metric,
        )

    @staticmethod
    def record_duplicate_detected(
        operation_id: str,
        user_id: int,
        flag_name: FeatureFlagName = FeatureFlagName.SYNC_IDEMPOTENT_V2,
    ) -> None:
        """
        Записывает метрику обнаружения дубликата.

        Args:
            operation_id: ID операции
            user_id: ID пользователя
            flag_name: Имя флага (по умолчанию SYNC_IDEMPOTENT_V2)
        """
        metric = {
            "timestamp": datetime.utcnow().isoformat(),
            "flag_name": flag_name.value,
            "operation_id": operation_id,
            "user_id": user_id,
        }

        FeatureFlagMetrics._metrics_store["duplicates"].append(metric)

        if len(FeatureFlagMetrics._metrics_store["duplicates"]) > 500:
            FeatureFlagMetrics._metrics_store["duplicates"] = (
                FeatureFlagMetrics._metrics_store["duplicates"][-500:]
            )

        logger.warning(
            "duplicate_detected",
            **metric,
        )

    @staticmethod
    def record_lock_contention(
        lock_key: str,
        user_id: int,
        flag_name: FeatureFlagName = FeatureFlagName.SYNC_IDEMPOTENT_V2,
    ) -> None:
        """
        Записывает метрику contention (конфликта) блокировки.

        Args:
            lock_key: Ключ блокировки
            user_id: ID пользователя
            flag_name: Имя флага (по умолчанию SYNC_IDEMPOTENT_V2)
        """
        metric = {
            "timestamp": datetime.utcnow().isoformat(),
            "flag_name": flag_name.value,
            "lock_key": lock_key,
            "user_id": user_id,
        }

        FeatureFlagMetrics._metrics_store["lock_contentions"].append(metric)

        if len(FeatureFlagMetrics._metrics_store["lock_contentions"]) > 500:
            FeatureFlagMetrics._metrics_store["lock_contentions"] = (
                FeatureFlagMetrics._metrics_store["lock_contentions"][-500:]
            )

        logger.warning(
            "lock_contention",
            **metric,
        )

    @staticmethod
    def record_retry_success(
        operation_id: str,
        user_id: int,
        attempt: int,
        flag_name: FeatureFlagName = FeatureFlagName.SYNC_IDEMPOTENT_V2,
    ) -> None:
        """
        Записывает успешный retry операции.

        Args:
            operation_id: ID операции
            user_id: ID пользователя
            attempt: Номер попытки (1, 2, 3...)
            flag_name: Имя флага (по умолчанию SYNC_IDEMPOTENT_V2)
        """
        metric = {
            "timestamp": datetime.utcnow().isoformat(),
            "flag_name": flag_name.value,
            "operation_id": operation_id,
            "user_id": user_id,
            "attempt": attempt,
            "success": True,
        }

        FeatureFlagMetrics._metrics_store["retries"].append(metric)

        if len(FeatureFlagMetrics._metrics_store["retries"]) > 500:
            FeatureFlagMetrics._metrics_store["retries"] = (
                FeatureFlagMetrics._metrics_store["retries"][-500:]
            )

        logger.info(
            "retry_success",
            **metric,
        )

    @staticmethod
    def record_retry_failed(
        operation_id: str,
        user_id: int,
        attempt: int,
        error_message: str,
        flag_name: FeatureFlagName = FeatureFlagName.SYNC_IDEMPOTENT_V2,
    ) -> None:
        """
        Записывает неудачный retry операции.

        Args:
            operation_id: ID операции
            user_id: ID пользователя
            attempt: Номер попытки (1, 2, 3...)
            error_message: Сообщение об ошибке
            flag_name: Имя флага (по умолчанию SYNC_IDEMPOTENT_V2)
        """
        metric = {
            "timestamp": datetime.utcnow().isoformat(),
            "flag_name": flag_name.value,
            "operation_id": operation_id,
            "user_id": user_id,
            "attempt": attempt,
            "success": False,
            "error_message": error_message,
        }

        FeatureFlagMetrics._metrics_store["retries"].append(metric)

        if len(FeatureFlagMetrics._metrics_store["retries"]) > 500:
            FeatureFlagMetrics._metrics_store["retries"] = (
                FeatureFlagMetrics._metrics_store["retries"][-500:]
            )

        logger.error(
            "retry_failed",
            **metric,
        )

    @staticmethod
    def get_metrics_summary(
        flag_name: Optional[FeatureFlagName] = None,
        hours: int = 24,
    ) -> dict:
        """
        Возвращает сводку метрик за указанный период.

        Args:
            flag_name: Имя флага (опционально)
            hours: Период в часах

        Returns:
            Словарь со сводкой метрик
        """
        summary = {
            "flag_checks_total": 0,
            "flag_enabled_count": 0,
            "flag_usage_new_path": 0,
            "flag_usage_legacy_path": 0,
            "flag_usage_success_rate": 0.0,
            "rollbacks_count": 0,
            "duplicates_count": 0,
            "lock_contentions_count": 0,
            "retries_success_count": 0,
            "retries_failed_count": 0,
            "retry_success_rate": 0.0,
        }

        # Фильтрация по флагу и времени
        cutoff_time = datetime.utcnow().timestamp() - (hours * 3600)

        for metric in FeatureFlagMetrics._metrics_store["flag_checks"]:
            metric_time = datetime.fromisoformat(metric["timestamp"]).timestamp()
            if metric_time < cutoff_time:
                continue
            if flag_name is not None and metric["flag_name"] != flag_name.value:
                continue

            summary["flag_checks_total"] += 1
            if metric["is_enabled"]:
                summary["flag_enabled_count"] += 1

        for metric in FeatureFlagMetrics._metrics_store["flag_usage"]:
            metric_time = datetime.fromisoformat(metric["timestamp"]).timestamp()
            if metric_time < cutoff_time:
                continue
            if flag_name is not None and metric["flag_name"] != flag_name.value:
                continue

            if metric["execution_path"] == "new":
                summary["flag_usage_new_path"] += 1
            else:
                summary["flag_usage_legacy_path"] += 1

        total_usage = (
            summary["flag_usage_new_path"] + summary["flag_usage_legacy_path"]
        )
        if total_usage > 0:
            success_count = sum(
                1
                for m in FeatureFlagMetrics._metrics_store["flag_usage"]
                if m.get("success", False)
            )
            summary["flag_usage_success_rate"] = (success_count / total_usage) * 100

        for metric in FeatureFlagMetrics._metrics_store["rollbacks"]:
            metric_time = datetime.fromisoformat(metric["timestamp"]).timestamp()
            if metric_time < cutoff_time:
                continue
            if flag_name is not None and metric["flag_name"] != flag_name.value:
                continue
            summary["rollbacks_count"] += 1

        for metric in FeatureFlagMetrics._metrics_store["duplicates"]:
            metric_time = datetime.fromisoformat(metric["timestamp"]).timestamp()
            if metric_time < cutoff_time:
                continue
            if flag_name is not None and metric["flag_name"] != flag_name.value:
                continue
            summary["duplicates_count"] += 1

        for metric in FeatureFlagMetrics._metrics_store["lock_contentions"]:
            metric_time = datetime.fromisoformat(metric["timestamp"]).timestamp()
            if metric_time < cutoff_time:
                continue
            if flag_name is not None and metric["flag_name"] != flag_name.value:
                continue
            summary["lock_contentions_count"] += 1

        retries_success = 0
        retries_failed = 0

        for metric in FeatureFlagMetrics._metrics_store["retries"]:
            metric_time = datetime.fromisoformat(metric["timestamp"]).timestamp()
            if metric_time < cutoff_time:
                continue
            if flag_name is not None and metric["flag_name"] != flag_name.value:
                continue

            if metric["success"]:
                retries_success += 1
            else:
                retries_failed += 1

        summary["retries_success_count"] = retries_success
        summary["retries_failed_count"] = retries_failed

        total_retries = retries_success + retries_failed
        if total_retries > 0:
            summary["retry_success_rate"] = (retries_success / total_retries) * 100

        return summary


# Удобные функции для использования
def record_flag_check(
    flag_name: FeatureFlagName,
    user_identifier: Optional[Union[int, str]] = None,
    is_enabled: bool = False,
    rollout_percentage: Optional[int] = None,
    is_whitelisted: bool = False,
) -> None:
    """Записывает метрику проверки флага"""
    FeatureFlagMetrics.record_flag_check(
        flag_name, user_identifier, is_enabled, rollout_percentage, is_whitelisted
    )


def record_flag_usage(
    flag_name: FeatureFlagName,
    user_identifier: Optional[Union[int, str]] = None,
    execution_path: str = "new",
    success: bool = True,
    error_message: Optional[str] = None,
    execution_time_ms: Optional[float] = None,
) -> None:
    """Записывает метрику использования флага"""
    FeatureFlagMetrics.record_flag_usage(
        flag_name, user_identifier, execution_path, success, error_message, execution_time_ms
    )


def record_rollback_event(
    flag_name: FeatureFlagName,
    reason: str,
    user_identifier: Optional[Union[int, str]] = None,
    error_details: Optional[str] = None,
) -> None:
    """Записывает событие rollback флага"""
    FeatureFlagMetrics.record_rollback_event(
        flag_name, reason, user_identifier, error_details
    )
