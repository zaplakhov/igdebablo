"""
Сервис расчёта метрик дашборда

Содержит все формулы для расчёта KPI согласно спецификации:
- Заказано (OrderedValue)
- Продано (SoldValue) 
- Выручка (Revenue)
- Расходы (ExpensesTotal)
- Валовая прибыль (GrossProfit)
- Возвраты (ReturnsValue)
"""

from decimal import Decimal
from typing import Dict, List, Optional, Any
from datetime import date
import logging

logger = logging.getLogger(__name__)


class MetricsService:
    """
    Сервис расчёта метрик дашборда
    
    Все метрики рассчитываются согласно спецификации:
    - Revenue = SoldValue - ReturnsValueSales
    - ExpensesTotal = Exp_cost + Exp_comm + Exp_log + Exp_stor + Exp_ads + Exp_acq + Exp_pen
    - GrossProfit = Revenue - ExpensesTotal
    """
    
    # Типы операций для классификации
    SALE_TYPES = ['sale', 'Продажа']
    RETURN_TYPES = ['return', 'Возврат', 'Частичный возврат']
    LOGISTICS_TYPES = ['logistics_delivery', 'logistics_return', 'Логистика']
    STORAGE_TYPES = ['storage', 'Хранение']
    COMMISSION_TYPES = ['commission', 'Комиссия']
    PENALTY_TYPES = ['penalty', 'Штраф']
    ACQUIRING_TYPES = ['acquiring', 'Эквайринг']
    PAID_ACCEPTANCE_TYPES = [
        'paid_acceptance',
        'acceptance',
        'acceptance_recalc',
        'Платная приёмка',
        'Платная приемка',
        'Пересчет платной приемки',
    ]
    
    @staticmethod
    def calculate_ordered(orders_data: List[Any]) -> Dict[str, Decimal]:
        """
        Расчёт карточки 'Заказано'
        
        OrderedValue = Σ finished_price по заказам WB.
        Для сверки с отчетом supplier-goods отмены не отбрасываются:
        WB показывает заказанный поток до последующих отмен/возвратов.
        
        Args:
            orders_data: Список записей OrderData
            
        Returns:
            Dict с ключами: value, quantity
        """
        total_value = Decimal(0)
        total_quantity = 0
        
        for order in orders_data:
            price_source = getattr(order, "finished_price", None) or getattr(order, "price_with_disc", None)
            price = Decimal(str(price_source)) if price_source else Decimal(0)
            quantity = 1 # В отчете по заказам обычно 1 запись = 1 товар
            
            total_value += price * quantity
            total_quantity += quantity
            
        return {
            "value": total_value,
            "quantity": total_quantity
        }

    
    @staticmethod
    def calculate_sold_value(sales_data: List[Any]) -> Dict[str, Decimal]:
        """
        Расчёт карточки 'Продано'
        
        SoldValue = Σ priceSale(d) где doc_type_name = 'Продажа'
        SoldQuantity = Σ quantity(d) для продаж
        
        Args:
            sales_data: Список записей SalesData
            
        Returns:
            Dict с ключами: value, quantity
        """
        total_value = Decimal(0)
        total_quantity = 0
        
        for sale in sales_data:
            op_type = str(getattr(sale, "operation_type", "") or "").lower()
            payment_reason = str(getattr(sale, "payment_reason", "") or "")
            document_type = str(getattr(sale, "document_type", "") or "")

            # Строго считаем продажами только sale/Продажа.
            # Fallback по reason+doc_type нужен для старых строк без operation_type.
            is_sale = (
                op_type in {"sale", "sale_inferred"}
                or (payment_reason == "Продажа" and document_type == "Продажа")
                or (not op_type and (sale.quantity or 0) > 0)
            )
            
            if is_sale:
                price = Decimal(str(sale.price)) if sale.price else Decimal(0)
                quantity = sale.quantity or 1
                total_value += price * quantity
                total_quantity += quantity
        
        return {
            "value": total_value,
            "quantity": total_quantity
        }
    
    @staticmethod
    def calculate_returns(sales_data: List[Any], revenue: Decimal) -> Dict[str, Any]:
        """
        Расчёт карточки 'Возвраты'
        
        ReturnsValueSales = Σ priceSale(d) где doc_type_name = 'Возврат' (отрицательные)
        ReturnsQuantity = Σ |quantity| возвратов
        ReturnsPercent = (ReturnsValueSales / Revenue) × 100%
        
        Args:
            sales_data: Список записей SalesData
            revenue: Выручка для расчёта процента
            
        Returns:
            Dict с ключами: value, quantity, percent
        """
        total_value = Decimal(0)
        total_quantity = 0
        
        for sale in sales_data:
            op_type = str(getattr(sale, "operation_type", "") or "").lower()
            payment_reason = str(getattr(sale, "payment_reason", "") or "")
            document_type = str(getattr(sale, "document_type", "") or "")

            # Строго считаем возвратами только return/Возврат.
            # Fallback по reason+doc_type нужен для старых строк без operation_type.
            is_return = (
                op_type in {"return", "возврат"}
                or (payment_reason == "Возврат" and document_type == "Возврат")
                or (not op_type and (sale.quantity or 0) < 0)
            )
            
            if is_return:
                price = Decimal(str(sale.price)) if sale.price else Decimal(0)
                quantity = abs(sale.quantity or 1)
                total_value += price * quantity
                total_quantity += quantity
        
        # Расчёт процента возвратов
        returns_percent = Decimal(0)
        if revenue > 0:
            returns_percent = (total_value / revenue) * 100
        
        return {
            "value": total_value,
            "quantity": total_quantity,
            "percent": round(returns_percent, 2)
        }
    
    @staticmethod
    def calculate_revenue(sold_value: Decimal, returns_value: Decimal) -> Decimal:
        """
        Расчёт карточки 'Выручка'
        
        Revenue = SoldValue - ReturnsValueSales
        
        Args:
            sold_value: Сумма продаж
            returns_value: Сумма возвратов
            
        Returns:
            Выручка
        """
        return sold_value - returns_value
    
    @staticmethod
    def calculate_expenses(
        sales_data: List[Any],
        advertising_total: Decimal = Decimal(0),
        cost_prices: Optional[Dict[str, Decimal]] = None,
        include_commission: bool = True,
    ) -> Dict[str, Decimal]:
        """
        Расчёт карточки 'Расходы'
        
        ExpensesTotal = Exp_cost + Exp_comm + Exp_log + Exp_stor + Exp_ads + Exp_acq + Exp_pen
        
        Args:
            sales_data: Список записей SalesData
            advertising_total: Сумма расходов на рекламу
            cost_prices: Словарь nm_id -> себестоимость (опционально)
            
        Returns:
            Dict с детализацией расходов по категориям
        """
        expenses = {
            "cost": Decimal(0),           # Себестоимость
            "commission": Decimal(0),     # Комиссия WB
            "logistics": Decimal(0),      # Логистика
            "storage": Decimal(0),        # Хранение
            "advertising": advertising_total,  # Реклама
            "acquiring": Decimal(0),      # Эквайринг
            "penalty": Decimal(0),        # Штрафы
        }
        
        for sale in sales_data:
            op_type = str(getattr(sale, "operation_type", "") or "").lower()
            payment_reason = str(getattr(sale, "payment_reason", "") or "")
            document_type = str(getattr(sale, "document_type", "") or "")
            quantity_raw = getattr(sale, "quantity", 0) or 0
            is_sale_for_cost = (
                op_type in {"sale", "sale_inferred"}
                or (payment_reason == "Продажа" and document_type == "Продажа")
                or (not op_type and quantity_raw >= 0)
            )
            is_sale = (
                op_type in {"sale", "sale_inferred"}
                or (payment_reason == "Продажа" and document_type == "Продажа")
                or (not op_type and quantity_raw > 0)
            )
            is_return = (
                op_type in {"return", "возврат"}
                or (payment_reason == "Возврат" and document_type == "Возврат")
                or (not op_type and quantity_raw < 0)
            )
            operation_sign = Decimal("-1") if is_return else Decimal("1")

            # Себестоимость из SalesData или справочника
            if is_sale_for_cost and sale.cost_price:
                # В legacy-метриках cost_price хранится как сумма по строке отчета.
                # Не умножаем на quantity, чтобы избежать завышения себестоимости.
                expenses["cost"] += Decimal(str(sale.cost_price))
            elif is_sale_for_cost and cost_prices and sale.nm_id:
                nm_id_str = str(sale.nm_id)
                if nm_id_str in cost_prices:
                    qty = sale.quantity or 1
                    expenses["cost"] += cost_prices[nm_id_str] * abs(qty)
            
            # Комиссия: используем только денежное поле commission.
            # commission_percent в исторических/сырых данных - это процент,
            # его нельзя суммировать как рубли.
            if include_commission:
                if is_sale or is_return:
                    expenses["commission"] += operation_sign * MetricsService._row_marketplace_commission_value(sale)
                elif hasattr(sale, 'commission') and sale.commission:
                    expenses["commission"] += Decimal(str(sale.commission))
                elif hasattr(sale, 'commission_percent') and sale.commission_percent:
                    # Legacy fallback для старых выгрузок/тестовых данных,
                    # где процент попадал в денежный столбец метрики.
                    expenses["commission"] += Decimal(str(sale.commission_percent))
            
            # Логистика: суммируем logistics
            # delivery_rub уже включен в sale.logistics при нормализации (wb_parser.py),
            # поэтому отдельно его добавлять не нужно, чтобы избежать двойного счета.
            # Принятая бизнес-логика: платная приемка учитывается как часть логистики.
            if hasattr(sale, 'logistics') and sale.logistics:
                expenses["logistics"] += Decimal(str(sale.logistics))
            elif hasattr(sale, 'delivery_rub') and sale.delivery_rub:
                expenses["logistics"] += Decimal(str(sale.delivery_rub))
            elif sale.operation_type in MetricsService.LOGISTICS_TYPES or sale.operation_type in MetricsService.PAID_ACCEPTANCE_TYPES:
                if sale.price:
                    expenses["logistics"] += abs(Decimal(str(sale.price)))
            
            # Хранение: используем поле storage_fee ИЛИ operation_type == storage
            if hasattr(sale, 'storage_fee') and sale.storage_fee:
                expenses["storage"] += Decimal(str(sale.storage_fee))
            elif sale.operation_type in MetricsService.STORAGE_TYPES:
                if sale.price:
                    expenses["storage"] += abs(Decimal(str(sale.price)))
            
            # Эквайринг: используем поле acquiring_fee ИЛИ operation_type == acquiring
            if hasattr(sale, 'acquiring_fee') and sale.acquiring_fee:
                if is_sale or is_return:
                    expenses["acquiring"] += operation_sign * abs(Decimal(str(sale.acquiring_fee)))
                else:
                    expenses["acquiring"] += Decimal(str(sale.acquiring_fee))
            elif sale.operation_type in MetricsService.ACQUIRING_TYPES:
                if sale.price:
                    expenses["acquiring"] += abs(Decimal(str(sale.price)))
            
            # Штрафы: используем поле penalty ИЛИ operation_type == penalty
            if hasattr(sale, 'penalty') and sale.penalty:
                expenses["penalty"] += abs(Decimal(str(sale.penalty)))
            elif sale.operation_type in MetricsService.PENALTY_TYPES:
                if sale.price:
                    expenses["penalty"] += abs(Decimal(str(sale.price)))

            if getattr(sale, "is_pnl_included", True) and op_type not in {"", "other", "unknown", "unclassified_money_flow"}:
                if hasattr(sale, 'deduction') and sale.deduction:
                    expenses["penalty"] += abs(Decimal(str(sale.deduction)))
                if hasattr(sale, 'additional_payment') and sale.additional_payment:
                    expenses["penalty"] -= Decimal(str(sale.additional_payment))
            
            # Реклама (если она есть в самой записи SalesData)
            if hasattr(sale, 'advertising') and sale.advertising:
                expenses["advertising"] += Decimal(str(sale.advertising))

            # Компенсация скидки (cashback_commission_change) - это УМЕНЬШЕНИЕ расходов (или увеличение прибыли)
            # В структуре расходов это обычно идет как отрицательная комиссия или отдельный пункт
            if include_commission and hasattr(sale, 'cashback_commission_change') and sale.cashback_commission_change:
                # Добавляем к комиссии со знаком минус или как отдельный пункт
                # Согласно WBService это часть расходов, но она может быть отрицательной
                expenses["commission"] += Decimal(str(sale.cashback_commission_change))
        
        # Общая сумма расходов
        expenses["total"] = sum([
            expenses["cost"],
            expenses["commission"],
            expenses["logistics"],
            expenses["storage"],
            expenses["advertising"],
            expenses["acquiring"],
            expenses["penalty"],
        ])
        
        return expenses

    @staticmethod
    def _row_gross_value(sale: Any) -> Decimal:
        price = Decimal(str(sale.price)) if getattr(sale, "price", None) else Decimal(0)
        quantity = abs(getattr(sale, "quantity", 0) or 1)
        return price * quantity

    @staticmethod
    def _row_commission_value(sale: Any) -> Decimal:
        commission = Decimal(str(getattr(sale, "commission", 0) or 0))
        cashback = Decimal(str(getattr(sale, "cashback_commission_change", 0) or 0))
        return commission + cashback

    @staticmethod
    def _row_acquiring_value(sale: Any) -> Decimal:
        return abs(Decimal(str(getattr(sale, "acquiring_fee", 0) or 0)))

    @staticmethod
    def _row_marketplace_commission_value(sale: Any) -> Decimal:
        """Полная комиссия WB: валовая продажа минус к перечислению минус эквайринг."""
        for_pay = Decimal(str(getattr(sale, "for_pay_amount", 0) or 0))
        if for_pay != 0:
            gross_value = MetricsService._row_gross_value(sale)
            commission = gross_value - abs(for_pay) - MetricsService._row_acquiring_value(sale)
            return commission if commission > 0 else Decimal(0)

        commission = MetricsService._row_commission_value(sale)
        if commission != 0:
            return abs(commission)

        legacy_commission = Decimal(str(getattr(sale, "commission_percent", 0) or 0))
        return abs(legacy_commission)

    @staticmethod
    def _has_wb_net_revenue_basis(sales_data: List[Any]) -> bool:
        for sale in sales_data:
            for_pay = Decimal(str(getattr(sale, "for_pay_amount", 0) or 0))
            commission = MetricsService._row_commission_value(sale)
            if for_pay != 0 or commission != 0:
                return True
        return False

    @staticmethod
    def calculate_wb_realized_revenue(sales_data: List[Any]) -> Dict[str, Any]:
        sold_value = Decimal(0)
        returns_value = Decimal(0)
        returns_quantity = 0

        for sale in sales_data:
            op_type = str(getattr(sale, "operation_type", "") or "").lower()
            payment_reason = str(getattr(sale, "payment_reason", "") or "")
            document_type = str(getattr(sale, "document_type", "") or "")
            quantity = abs(getattr(sale, "quantity", 0) or 1)

            is_sale = (
                op_type in {"sale", "sale_inferred"}
                or (payment_reason == "Продажа" and document_type == "Продажа")
                or (not op_type and (getattr(sale, "quantity", 0) or 0) > 0)
            )
            is_return = (
                op_type in {"return", "возврат"}
                or (payment_reason == "Возврат" and document_type == "Возврат")
                or (not op_type and (getattr(sale, "quantity", 0) or 0) < 0)
            )

            if is_sale:
                sold_value += MetricsService._row_gross_value(sale)
            elif is_return:
                returns_value += MetricsService._row_gross_value(sale)
                returns_quantity += quantity

        return {
            "sold_value": sold_value,
            "returns_value": returns_value,
            "returns_quantity": returns_quantity,
            "revenue": sold_value - returns_value,
        }
    
    @staticmethod
    def calculate_gross_profit(revenue: Decimal, expenses_total: Decimal) -> Decimal:
        """
        Расчёт карточки 'Валовая прибыль'
        
        GrossProfit = Revenue - ExpensesTotal
        
        Args:
            revenue: Выручка
            expenses_total: Общая сумма расходов
            
        Returns:
            Валовая прибыль
        """
        return revenue - expenses_total
    
    @staticmethod
    def calculate_period_dynamics(
        current_value: Decimal,
        previous_value: Decimal
    ) -> Dict[str, Any]:
        """
        Расчёт динамики периодов
        
        DeltaPercent = ((current - previous) / previous) × 100%
        
        Args:
            current_value: Значение текущего периода
            previous_value: Значение предыдущего периода
            
        Returns:
            Dict с ключами: delta_value, delta_percent, trend
        """
        delta_value = current_value - previous_value
        
        if previous_value == 0:
            delta_percent = Decimal(100) if current_value > 0 else Decimal(0)
        else:
            delta_percent = (delta_value / previous_value) * 100
        
        trend = "up" if delta_value > 0 else ("down" if delta_value < 0 else "neutral")
        
        return {
            "delta_value": delta_value,
            "delta_percent": round(delta_percent, 2),
            "trend": trend
        }
    
    @staticmethod
    def calculate_all_kpis(
        sales_data: List[Any],
        orders_data: Optional[List[Any]] = None,
        advertising_total: Decimal = Decimal(0),
        cost_prices: Optional[Dict[str, Decimal]] = None
    ) -> Dict[str, Any]:
        """
        Расчёт всех KPI дашборда
        
        Args:
            sales_data: Список записей SalesData
            orders_data: Список записей OrderData (опционально)
            advertising_total: Сумма расходов на рекламу
            cost_prices: Словарь nm_id -> себестоимость
            
        Returns:
            Полный набор KPI
        """
        # 0. Заказано
        ordered_value = Decimal(0)
        ordered_quantity = 0
        if orders_data:
            ordered = MetricsService.calculate_ordered(orders_data)
            ordered_value = ordered["value"]
            ordered_quantity = ordered["quantity"]
        else:
            # Fallback if no orders_data provided (for compatibility)
            # Some users might want an estimate: Sold * 1.1 or similar, 
            # but it's better to return 0 or calculate from sales if possible.
            # Using 0 is safest when data is missing.
            pass

        # 1. Продано
        sold = MetricsService.calculate_sold_value(sales_data)
        sold_value = sold["value"]
        sold_quantity = sold["quantity"]
        
        # 2. Выручка и возвраты считаются по валовой стоимости товара.
        # WB-удержания (комиссия маркетплейса и эквайринг) идут в расходы.
        returns_preliminary = MetricsService.calculate_returns(sales_data, Decimal(0))
        returns_value = returns_preliminary["value"]
        returns_quantity = returns_preliminary["quantity"]
        revenue = MetricsService.calculate_revenue(sold_value, returns_value)
        if orders_data:
            ordered_value += returns_value
            ordered_quantity += returns_quantity
        
        # 4. Пересчитываем процент возвратов с правильной выручкой
        returns_percent = Decimal(0)
        if revenue > 0:
            returns_percent = (returns_value / revenue) * 100
        
        # 5. Расходы
        expenses = MetricsService.calculate_expenses(
            sales_data,
            advertising_total,
            cost_prices,
            include_commission=True,
        )
        
        # 6. Валовая прибыль
        gross_profit = MetricsService.calculate_gross_profit(revenue, expenses["total"])
        
        return {
            "ordered": ordered_value,
            "ordered_quantity": ordered_quantity,
            "sales": sold_value,  # Продано (для обратной совместимости)
            "revenue": revenue,
            "cost": expenses["cost"],
            "expenses": expenses["total"],
            "expenses_breakdown": expenses,
            "gross_profit": gross_profit,
            "returns": returns_value,
            "returns_percent": round(returns_percent, 2),
            "returns_quantity": returns_quantity,
            "advertising": advertising_total,
            "sold_quantity": sold_quantity,
        }
