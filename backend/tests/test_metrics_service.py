"""
Юнит-тесты для MetricsService

Тестирует все формулы расчёта метрик согласно спецификации.
"""

import pytest
from decimal import Decimal
from unittest.mock import MagicMock
from app.services.metrics_service import MetricsService


class MockSalesData:
    """Мок для SalesData"""
    def __init__(
        self,
        price=None,
        quantity=1,
        operation_type=None,
        cost_price=None,
        commission_percent=None,
        delivery_rub=None,
        nm_id=None,
    ):
        self.price = price
        self.quantity = quantity
        self.operation_type = operation_type
        self.cost_price = cost_price
        self.commission_percent = commission_percent
        self.delivery_rub = delivery_rub
        self.nm_id = nm_id


class TestCalculateSoldValue:
    """Тесты для calculate_sold_value"""
    
    def test_empty_data(self):
        """Пустые данные возвращают нули"""
        result = MetricsService.calculate_sold_value([])
        assert result["value"] == Decimal(0)
        assert result["quantity"] == 0
    
    def test_single_sale(self):
        """Одна продажа"""
        sales = [MockSalesData(price=1000, quantity=1, operation_type="sale")]
        result = MetricsService.calculate_sold_value(sales)
        assert result["value"] == Decimal(1000)
        assert result["quantity"] == 1
    
    def test_multiple_sales(self):
        """Несколько продаж"""
        sales = [
            MockSalesData(price=1000, quantity=2, operation_type="sale"),
            MockSalesData(price=500, quantity=3, operation_type="sale"),
        ]
        result = MetricsService.calculate_sold_value(sales)
        assert result["value"] == Decimal(3500)  # 1000*2 + 500*3
        assert result["quantity"] == 5
    
    def test_ignores_returns(self):
        """Возвраты не учитываются"""
        sales = [
            MockSalesData(price=1000, quantity=1, operation_type="sale"),
            MockSalesData(price=500, quantity=-1, operation_type="return"),
        ]
        result = MetricsService.calculate_sold_value(sales)
        assert result["value"] == Decimal(1000)
        assert result["quantity"] == 1
    
    def test_positive_quantity_as_sale(self):
        """Положительный quantity считается продажей"""
        sales = [MockSalesData(price=1000, quantity=2)]
        result = MetricsService.calculate_sold_value(sales)
        assert result["value"] == Decimal(2000)


class TestCalculateReturns:
    """Тесты для calculate_returns"""
    
    def test_empty_data(self):
        """Пустые данные"""
        result = MetricsService.calculate_returns([], Decimal(1000))
        assert result["value"] == Decimal(0)
        assert result["quantity"] == 0
        assert result["percent"] == Decimal(0)
    
    def test_single_return(self):
        """Один возврат"""
        sales = [MockSalesData(price=500, quantity=-1, operation_type="return")]
        result = MetricsService.calculate_returns(sales, Decimal(1000))
        assert result["value"] == Decimal(500)
        assert result["quantity"] == 1
        assert result["percent"] == Decimal(50)
    
    def test_return_by_operation_type(self):
        """Возврат по operation_type"""
        sales = [MockSalesData(price=300, quantity=1, operation_type="Возврат")]
        result = MetricsService.calculate_returns(sales, Decimal(1000))
        assert result["value"] == Decimal(300)
    
    def test_zero_revenue_percent(self):
        """Процент при нулевой выручке"""
        sales = [MockSalesData(price=500, quantity=-1)]
        result = MetricsService.calculate_returns(sales, Decimal(0))
        assert result["percent"] == Decimal(0)


class TestCalculateRevenue:
    """Тесты для calculate_revenue"""
    
    def test_basic_revenue(self):
        """Базовый расчёт выручки"""
        result = MetricsService.calculate_revenue(
            sold_value=Decimal(10000),
            returns_value=Decimal(1000)
        )
        assert result == Decimal(9000)
    
    def test_zero_returns(self):
        """Выручка без возвратов"""
        result = MetricsService.calculate_revenue(
            sold_value=Decimal(10000),
            returns_value=Decimal(0)
        )
        assert result == Decimal(10000)
    
    def test_negative_revenue(self):
        """Отрицательная выручка при больших возвратах"""
        result = MetricsService.calculate_revenue(
            sold_value=Decimal(1000),
            returns_value=Decimal(2000)
        )
        assert result == Decimal(-1000)


class TestCalculateExpenses:
    """Тесты для calculate_expenses"""
    
    def test_empty_data(self):
        """Пустые данные"""
        result = MetricsService.calculate_expenses([])
        assert result["total"] == Decimal(0)
        assert result["cost"] == Decimal(0)
        assert result["logistics"] == Decimal(0)
    
    def test_cost_from_sales_data(self):
        """Себестоимость из SalesData"""
        sales = [
            MockSalesData(cost_price=100),
            MockSalesData(cost_price=200),
        ]
        result = MetricsService.calculate_expenses(sales)
        assert result["cost"] == Decimal(300)

    def test_cost_ignores_non_sale_operations(self):
        """Себестоимость не учитывается для логистики и других не-товарных операций"""
        sales = [
            MockSalesData(cost_price=100, operation_type="sale"),
            MockSalesData(cost_price=100, operation_type="logistics_delivery"),
            MockSalesData(cost_price=100, operation_type="storage"),
        ]

        result = MetricsService.calculate_expenses(sales)

        assert result["cost"] == Decimal(100)
    
    def test_logistics_from_delivery_rub(self):
        """Логистика из delivery_rub"""
        sales = [
            MockSalesData(delivery_rub=50),
            MockSalesData(delivery_rub=30),
        ]
        result = MetricsService.calculate_expenses(sales)
        assert result["logistics"] == Decimal(80)
    
    def test_advertising_passed_separately(self):
        """Реклама передаётся отдельно"""
        result = MetricsService.calculate_expenses([], advertising_total=Decimal(5000))
        assert result["advertising"] == Decimal(5000)
    
    def test_total_sum(self):
        """Общая сумма расходов"""
        sales = [
            MockSalesData(cost_price=100, delivery_rub=50, commission_percent=20),
        ]
        result = MetricsService.calculate_expenses(sales, advertising_total=Decimal(1000))
        expected_total = Decimal(100) + Decimal(50) + Decimal(20) + Decimal(1000)
        assert result["total"] == expected_total


class TestCalculateGrossProfit:
    """Тесты для calculate_gross_profit"""
    
    def test_positive_profit(self):
        """Положительная прибыль"""
        result = MetricsService.calculate_gross_profit(
            revenue=Decimal(10000),
            expenses_total=Decimal(3000)
        )
        assert result == Decimal(7000)
    
    def test_negative_profit(self):
        """Убыток"""
        result = MetricsService.calculate_gross_profit(
            revenue=Decimal(5000),
            expenses_total=Decimal(8000)
        )
        assert result == Decimal(-3000)
    
    def test_zero_profit(self):
        """Нулевая прибыль"""
        result = MetricsService.calculate_gross_profit(
            revenue=Decimal(5000),
            expenses_total=Decimal(5000)
        )
        assert result == Decimal(0)


class TestCalculatePeriodDynamics:
    """Тесты для calculate_period_dynamics"""
    
    def test_growth(self):
        """Рост показателя"""
        result = MetricsService.calculate_period_dynamics(
            current_value=Decimal(1200),
            previous_value=Decimal(1000)
        )
        assert result["delta_value"] == Decimal(200)
        assert result["delta_percent"] == Decimal(20)
        assert result["trend"] == "up"
    
    def test_decline(self):
        """Падение показателя"""
        result = MetricsService.calculate_period_dynamics(
            current_value=Decimal(800),
            previous_value=Decimal(1000)
        )
        assert result["delta_value"] == Decimal(-200)
        assert result["delta_percent"] == Decimal(-20)
        assert result["trend"] == "down"
    
    def test_no_change(self):
        """Без изменений"""
        result = MetricsService.calculate_period_dynamics(
            current_value=Decimal(1000),
            previous_value=Decimal(1000)
        )
        assert result["delta_value"] == Decimal(0)
        assert result["trend"] == "neutral"
    
    def test_zero_previous(self):
        """Предыдущий период = 0"""
        result = MetricsService.calculate_period_dynamics(
            current_value=Decimal(1000),
            previous_value=Decimal(0)
        )
        assert result["delta_percent"] == Decimal(100)


class TestCalculateAllKpis:
    """Интеграционные тесты для calculate_all_kpis"""
    
    def test_full_calculation(self):
        """Полный расчёт всех KPI"""
        sales = [
            # Продажи
            MockSalesData(
                price=1000, quantity=2, operation_type="sale",
                cost_price=200, delivery_rub=50
            ),
            MockSalesData(
                price=500, quantity=1, operation_type="sale",
                cost_price=100, delivery_rub=30
            ),
            # Возврат
            MockSalesData(
                price=1000, quantity=-1, operation_type="return",
                delivery_rub=50
            ),
        ]
        
        result = MetricsService.calculate_all_kpis(
            sales_data=sales,
            advertising_total=Decimal(500)
        )
        
        # Продано: 1000*2 + 500*1 = 2500
        assert result["sales"] == Decimal(2500)
        
        # Возвраты: 1000*1 = 1000
        assert result["returns"] == Decimal(1000)
        
        # Выручка: 2500 - 1000 = 1500
        assert result["revenue"] == Decimal(1500)
        
        # Себестоимость: 200 + 100 = 300
        assert result["cost"] == Decimal(300)
        
        # Реклама: 500
        assert result["advertising"] == Decimal(500)
