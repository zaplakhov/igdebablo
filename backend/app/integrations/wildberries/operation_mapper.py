"""
Маппер операций Wildberries

Этот модуль обеспечивает классификацию операций Wildberries
в соответствии с docs/WB_CLASSIFICATION.md.
"""
import logging
from typing import List

from app.utils.wb_parser import classify_operation

logger = logging.getLogger(__name__)


class WBOperationMapper:
    """
    Маппер для классификации операций

    Обеспечивает консистентную классификацию в соответствии с docs/WB_CLASSIFICATION.md
    """

    # Ссылка на существующую функцию классификации
    classify = staticmethod(classify_operation)

    @staticmethod
    def get_all_operation_types() -> List[str]:
        """
        Возвращает список всех поддерживаемых типов операций

        Returns:
            Список кодов типов операций
        """
        return [
            "sale",  # Продажа
            "sale_inferred",  # Продажа, восстановленная по денежным признакам
            "return",  # Возврат
            "logistics_delivery",  # Логистика (доставка)
            "logistics_return",  # Логистика (возврат)
            "reimbursement",  # Возмещение издержек
            "pvz_reimbursement",  # Возмещение за ПВЗ
            "storage",  # Хранение
            "logistics_correction",  # Коррекция логистики
            "withholding",  # Удержание
            "penalty",  # Штрафы
            "acquiring_correction",  # Корректировка эквайринга
            "storage_recalc",  # Пересчет хранения
            "acceptance_recalc",  # Пересчет платной приемки
            "logistics_reversal",  # Сторно логистики
            "acceptance",  # Платная приемка
            "damage_compensation",  # Компенсация ущерба
            "loyalty_discount_compensation",  # Компенсация скидки лояльности
            "sales_correction",  # Коррекция продаж
            "voluntary_return_compensation",  # Добровольная компенсация при возврате
            "payment_schedule_change",  # Изменение срока перечисления
            "unclassified_money_flow",  # Денежная строка без надежной классификации
            "other",  # Другое
        ]

    @staticmethod
    def is_operation_type_valid(operation_type: str) -> bool:
        """
        Проверяет валидность типа операции

        Args:
            operation_type: Код типа операции

        Returns:
            True если тип операции валидный
        """
        return operation_type in WBOperationMapper.get_all_operation_types()
