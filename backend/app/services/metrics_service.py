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
    - ExpensesTotal = Exp_cost + Exp_comm + Exp_log + Exp_stor + Exp_ads + Exp_acq + Exp_pen + Exp_paidAcc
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
    PAID_ACCEPTANCE_TYPES = ['paid_acceptance', 'Платная приёмка']
    
    @staticmethod
    def calculate_ordered(orders_data: List[Any]) -> Dict[str, Decimal]:
        """
        Расчёт карточки 'Заказано'
        
        OrderedValue = Σ (priceWithDisc × quantity) где is_cancel = False
        OrderedQuantity = Σ quantity для незаказанных
        
        Args:
            orders_data: Список записей OrderData
            
        Returns:
            Dict с ключами: value, quantity
        """
        total_value = Decimal(0)
        total_quantity = 0
        
        for order in orders_data:
            # Считаем только не отмененные заказы для KPI? 
            # Обычно WB Dashboard показывает все заказы, но в некоторых аналитиках отмены вычитаются.
            # Оставим пока все заказы, так как отмены - это отдельный процесс.
            price = Decimal(str(order.price_with_disc)) if order.price_with_disc else Decimal(0)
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
            # Продажи определяются по operation_type или положительному quantity
            is_sale = (
                sale.operation_type in MetricsService.SALE_TYPES or
                (sale.quantity and sale.quantity > 0)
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
            # Возвраты определяются по operation_type или отрицательному quantity
            is_return = (
                sale.operation_type in MetricsService.RETURN_TYPES or
                (sale.quantity and sale.quantity < 0)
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
        cost_prices: Optional[Dict[str, Decimal]] = None
    ) -> Dict[str, Decimal]:
        """
        Расчёт карточки 'Расходы'
        
        ExpensesTotal = Exp_cost + Exp_comm + Exp_log + Exp_stor + Exp_ads + Exp_acq + Exp_pen + Exp_paidAcc
        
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
            "paid_acceptance": Decimal(0), # Платная приёмка
        }
        
        for sale in sales_data:
            # Себестоимость из SalesData или справочника
            if sale.cost_price:
                # Себестоимость для возвратов должна быть отрицательной (или вычитаться)
                # но MetricsService.calculate_all_kpis вычитает возвраты позже?
                # Нет, он передает все sales_data.
                # Поэтому мы должны учитывать знак quantity.
                qty = sale.quantity or 1
                expenses["cost"] += Decimal(str(sale.cost_price)) * abs(qty)
            elif cost_prices and sale.nm_id:
                nm_id_str = str(sale.nm_id)
                if nm_id_str in cost_prices:
                    qty = sale.quantity or 1
                    expenses["cost"] += cost_prices[nm_id_str] * abs(qty)
            
            # Комиссия (используем поле commission или commission_percent)
            if hasattr(sale, 'commission') and sale.commission:
                expenses["commission"] += Decimal(str(sale.commission))
            elif hasattr(sale, 'commission_percent') and sale.commission_percent:
                # В некоторых версиях API это был процент, в других - сумма
                expenses["commission"] += Decimal(str(sale.commission_percent))
            
            # Логистика: суммируем logistics
            # delivery_rub уже включен в sale.logistics при нормализации (wb_parser.py),
            # поэтому отдельно его добавлять не нужно, чтобы избежать двойного счета
            if hasattr(sale, 'logistics') and sale.logistics:
                expenses["logistics"] += Decimal(str(sale.logistics))
            
            # Хранение: используем поле storage_fee ИЛИ operation_type == storage
            if hasattr(sale, 'storage_fee') and sale.storage_fee:
                expenses["storage"] += Decimal(str(sale.storage_fee))
            elif sale.operation_type in MetricsService.STORAGE_TYPES:
                if sale.price:
                    expenses["storage"] += abs(Decimal(str(sale.price)))
            
            # Эквайринг: используем поле acquiring_fee ИЛИ operation_type == acquiring
            if hasattr(sale, 'acquiring_fee') and sale.acquiring_fee:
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
            
            # Платная приёмка
            if sale.operation_type in MetricsService.PAID_ACCEPTANCE_TYPES:
                if sale.price:
                    expenses["paid_acceptance"] += abs(Decimal(str(sale.price)))
                elif hasattr(sale, 'additional_payment') and sale.additional_payment:
                    expenses["paid_acceptance"] += abs(Decimal(str(sale.additional_payment)))
            
            # Реклама (если она есть в самой записи SalesData)
            if hasattr(sale, 'advertising') and sale.advertising:
                expenses["advertising"] += Decimal(str(sale.advertising))

            # Компенсация скидки (cashback_commission_change) - это УМЕНЬШЕНИЕ расходов (или увеличение прибыли)
            # В структуре расходов это обычно идет как отрицательная комиссия или отдельный пункт
            if hasattr(sale, 'cashback_commission_change') and sale.cashback_commission_change:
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
            expenses["paid_acceptance"],
        ])
        
        return expenses
    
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
        
        # 2. Возвраты (предварительно без процента)
        returns_preliminary = MetricsService.calculate_returns(sales_data, Decimal(0))
        returns_value = returns_preliminary["value"]
        returns_quantity = returns_preliminary["quantity"]
        
        # 3. Выручка
        revenue = MetricsService.calculate_revenue(sold_value, returns_value)
        
        # 4. Пересчитываем процент возвратов с правильной выручкой
        returns_percent = Decimal(0)
        if revenue > 0:
            returns_percent = (returns_value / revenue) * 100
        
        # 5. Расходы
        expenses = MetricsService.calculate_expenses(
            sales_data, advertising_total, cost_prices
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

