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
                expenses["cost"] += Decimal(str(sale.cost_price))
            elif cost_prices and sale.nm_id:
                nm_id_str = str(sale.nm_id)
                if nm_id_str in cost_prices:
                    expenses["cost"] += cost_prices[nm_id_str]
            
            # Комиссия
            if sale.commission_percent:
                expenses["commission"] += Decimal(str(sale.commission_percent))
            
            # Логистика (delivery_rub из sales_data)
            if sale.delivery_rub:
                expenses["logistics"] += Decimal(str(sale.delivery_rub))
            
            # Хранение
            if sale.operation_type in MetricsService.STORAGE_TYPES:
                if sale.price:
                    expenses["storage"] += abs(Decimal(str(sale.price)))
            
            # Эквайринг
            if sale.operation_type in MetricsService.ACQUIRING_TYPES:
                if sale.price:
                    expenses["acquiring"] += abs(Decimal(str(sale.price)))
            
            # Штрафы
            if sale.operation_type in MetricsService.PENALTY_TYPES:
                if sale.price:
                    expenses["penalty"] += abs(Decimal(str(sale.price)))
            
            # Платная приёмка
            if sale.operation_type in MetricsService.PAID_ACCEPTANCE_TYPES:
                if sale.price:
                    expenses["paid_acceptance"] += abs(Decimal(str(sale.price)))
        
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
        advertising_total: Decimal = Decimal(0),
        cost_prices: Optional[Dict[str, Decimal]] = None
    ) -> Dict[str, Any]:
        """
        Расчёт всех KPI дашборда
        
        Args:
            sales_data: Список записей SalesData
            advertising_total: Сумма расходов на рекламу
            cost_prices: Словарь nm_id -> себестоимость
            
        Returns:
            Полный набор KPI
        """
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
