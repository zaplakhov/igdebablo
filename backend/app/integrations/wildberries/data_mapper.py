"""
Утилиты для маппинга данных Wildberries

Этот модуль содержит вспомогательные функции для работы с данными WB API.
"""
import logging
from datetime import datetime
from decimal import Decimal
from typing import Dict, Optional, List

from app.integrations.wildberries.types import WBDomainOperation
from app.integrations.wildberries.exceptions import WBDataMappingError

logger = logging.getLogger(__name__)


class WBDataMapperUtils:
    """
    Утилиты для маппинга данных Wildberries

    Содержит вспомогательные методы для работы с данными WB API.
    """

    @staticmethod
    def parse_date(date_str: str) -> datetime:
        """
        Парсинг даты из формата WB API

        Args:
            date_str: Дата в формате WB (ISO или YYYY-MM-DD)

        Returns:
            Объект datetime

        Raises:
            WBDataMappingError: Если дату не удалось распарсить
        """
        try:
            # WB API возвращает дату в формате ISO
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except (ValueError, AttributeError) as e:
            # Fallback на другой формат
            try:
                return datetime.strptime(date_str, "%Y-%m-%d")
            except (ValueError, AttributeError) as e2:
                raise WBDataMappingError(
                    f"Не удалось распарсить дату: {date_str}",
                    raw_data={"date_str": date_str}
                )

    @staticmethod
    def safe_decimal(value, default: Decimal = Decimal("0")) -> Decimal:
        """
        Безопасное преобразование в Decimal

        Args:
            value: Значение для преобразования
            default: Значение по умолчанию

        Returns:
            Decimal значение
        """
        try:
            if value is None:
                return default
            return Decimal(str(value))
        except (ValueError, TypeError):
            return default
