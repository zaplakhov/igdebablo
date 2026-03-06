"""
Feature Flags - проверка и логика включения
"""
import hashlib
from typing import Optional, Union
from enum import Enum
from app.features.config import feature_flag_config
import structlog

logger = structlog.get_logger(__name__)


class FeatureFlagName(str, Enum):
    """Имена feature flags"""
    WB_ADAPTER_V2 = "wb_adapter_v2"
    SYNC_IDEMPOTENT_V2 = "sync_idempotent_v2"
    ENDPOINT_SERVICE_V2 = "endpoint_service_v2"


class FeatureFlags:
    """Класс для работы с feature flags"""

    @staticmethod
    def _get_flag_config(flag_name: FeatureFlagName) -> tuple[int, list[bool], bool]:
        """Возвращает конфигурацию для флага (rollout %, whitelist, force enable)"""
        if flag_name == FeatureFlagName.WB_ADAPTER_V2:
            return (
                feature_flag_config.WB_ADAPTER_V2_ROLLOUT_PERCENT,
                feature_flag_config.wb_adapter_v2_whitelist_list,
                feature_flag_config.WB_ADAPTER_V2_FORCE_ENABLE,
            )
        elif flag_name == FeatureFlagName.SYNC_IDEMPOTENT_V2:
            return (
                feature_flag_config.SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT,
                feature_flag_config.sync_idempotent_v2_whitelist_list,
                feature_flag_config.SYNC_IDEMPOTENT_V2_FORCE_ENABLE,
            )
        elif flag_name == FeatureFlagName.ENDPOINT_SERVICE_V2:
            return (
                feature_flag_config.ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT,
                feature_flag_config.endpoint_service_v2_whitelist_list,
                feature_flag_config.ENDPOINT_SERVICE_V2_FORCE_ENABLE,
            )
        else:
            raise ValueError(f"Unknown feature flag: {flag_name}")

    @staticmethod
    def _is_user_whitelisted(
        user_identifier: Union[int, str], whitelist: list[bool]
    ) -> bool:
        """Проверяет, находится ли пользователь в whitelist"""
        user_str = str(user_identifier)
        return user_str in whitelist

    @staticmethod
    def _is_user_in_rollout(
        user_identifier: Union[int, str], rollout_percentage: int
    ) -> bool:
        """
        Определяет, попадает ли пользователь в rollout на основе хеша ID.

        Использует детерминированный хеш для консистентного поведения.
        """
        if rollout_percentage <= 0:
            return False
        if rollout_percentage >= 100:
            return True

        # Создаем детерминированный хеш от user_identifier
        user_str = str(user_identifier)
        hash_value = int(hashlib.sha256(user_str.encode()).hexdigest(), 16)

        # Переводим в диапазон 0-99
        bucket = hash_value % 100

        return bucket < rollout_percentage

    @staticmethod
    def is_enabled(
        flag_name: FeatureFlagName,
        user_identifier: Optional[Union[int, str]] = None,
        force_check: bool = False,
    ) -> bool:
        """
        Проверяет, включен ли feature flag для пользователя.

        Priority:
        1. Force enable (если флаг включен принудительно для всех)
        2. Whitelist (если пользователь в whitelist)
        3. Rollout percentage (на основе детерминированного хеша)

        Args:
            flag_name: Имя флага
            user_identifier: ID или email пользователя (опционально)
            force_check: Принудительная проверка без кеширования

        Returns:
            True если флаг включен, иначе False
        """
        rollout_pct, whitelist, force_enable = FeatureFlags._get_flag_config(
            flag_name
        )

        # 1. Force enable имеет наивысший приоритет
        if force_enable:
            logger.debug(
                "feature_flag_force_enabled",
                flag=flag_name.value,
                reason="force_enable=True",
            )
            return True

        # 2. Whitelist проверяем, если есть user_identifier
        if user_identifier is not None and FeatureFlags._is_user_whitelisted(
            user_identifier, whitelist
        ):
            logger.debug(
                "feature_flag_whitelisted",
                flag=flag_name.value,
                user=user_identifier,
            )
            return True

        # 3. Rollout percentage (если нет user_identifier, используем 50% для anonymous)
        if user_identifier is None:
            logger.warning(
                "feature_flag_no_user_identifier",
                flag=flag_name.value,
                using_default="50% of traffic",
            )
            return rollout_pct >= 50

        return FeatureFlags._is_user_in_rollout(user_identifier, rollout_pct)

    @staticmethod
    def get_rollout_percentage(flag_name: FeatureFlagName) -> int:
        """Возвращает текущий процент rollout для флага"""
        rollout_pct, _, _ = FeatureFlags._get_flag_config(flag_name)
        return rollout_pct

    @staticmethod
    def is_user_whitelisted(
        flag_name: FeatureFlagName, user_identifier: Union[int, str]
    ) -> bool:
        """Проверяет, находится ли пользователь в whitelist"""
        _, whitelist, _ = FeatureFlags._get_flag_config(flag_name)
        return FeatureFlags._is_user_whitelisted(user_identifier, whitelist)


# Удобные функции для использования
def is_enabled(
    flag_name: FeatureFlagName,
    user_identifier: Optional[Union[int, str]] = None,
    force_check: bool = False,
) -> bool:
    """Проверяет, включен ли feature flag для пользователя"""
    return FeatureFlags.is_enabled(flag_name, user_identifier, force_check)


def get_rollout_percentage(flag_name: FeatureFlagName) -> int:
    """Возвращает текущий процент rollout для флага"""
    return FeatureFlags.get_rollout_percentage(flag_name)


def is_user_whitelisted(
    flag_name: FeatureFlagName, user_identifier: Union[int, str]
) -> bool:
    """Проверяет, находится ли пользователь в whitelist"""
    return FeatureFlags.is_user_whitelisted(flag_name, user_identifier)
