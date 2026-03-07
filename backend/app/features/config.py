"""
Конфигурация Feature Flags через переменные окружения
"""
from pydantic_settings import BaseSettings
from typing import List
import os


class FeatureFlagConfig(BaseSettings):
    """Конфигурация feature flags из переменных окружения"""

    # Feature Flags Rollout Percentage (0-100)
    # 0 = dark mode (выключено)
    # 100 = полное включение
    WB_ADAPTER_V2_ROLLOUT_PERCENT: int = 0
    SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT: int = 0
    ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT: int = 0

    # Feature Flags Whitelist (разделенные запятой email/ID пользователей)
    WB_ADAPTER_V2_WHITELIST: str = ""
    SYNC_IDEMPOTENT_V2_WHITELIST: str = ""
    ENDPOINT_SERVICE_V2_WHITELIST: str = ""

    # Feature Flags Force Enable (для тестирования admin users)
    WB_ADAPTER_V2_FORCE_ENABLE: bool = False
    SYNC_IDEMPOTENT_V2_FORCE_ENABLE: bool = False
    ENDPOINT_SERVICE_V2_FORCE_ENABLE: bool = False

    @property
    def wb_adapter_v2_whitelist_list(self) -> List[str]:
        """Возвращает список whitelist для WB Adapter V2"""
        return [
            item.strip()
            for item in self.WB_ADAPTER_V2_WHITELIST.split(",")
            if item.strip()
        ]

    @property
    def sync_idempotent_v2_whitelist_list(self) -> List[str]:
        """Возвращает список whitelist для Sync Idempotent V2"""
        return [
            item.strip()
            for item in self.SYNC_IDEMPOTENT_V2_WHITELIST.split(",")
            if item.strip()
        ]

    @property
    def endpoint_service_v2_whitelist_list(self) -> List[str]:
        """Возвращает список whitelist для Endpoint Service V2"""
        return [
            item.strip()
            for item in self.ENDPOINT_SERVICE_V2_WHITELIST.split(",")
            if item.strip()
        ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"


feature_flag_config = FeatureFlagConfig()
