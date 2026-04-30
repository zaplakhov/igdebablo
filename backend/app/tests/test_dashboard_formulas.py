from decimal import Decimal

from app.services.dashboard_formulas_service import DashboardFormulasService


def test_dashboard_formulas_compute_core_metrics() -> None:
    sold = Decimal("1500")
    returns = Decimal("200")
    revenue = DashboardFormulasService.revenue(sold, returns)
    expenses = DashboardFormulasService.expenses(
        cost=Decimal("500"),
        commission=Decimal("100"),
        logistics=Decimal("80"),
        storage=Decimal("20"),
        advertising=Decimal("60"),
        acquiring=Decimal("10"),
        penalty=Decimal("5"),
    )
    gross_profit = DashboardFormulasService.gross_profit(revenue, expenses)
    margin = DashboardFormulasService.ratio(gross_profit, revenue)
    roi = DashboardFormulasService.ratio(gross_profit, Decimal("500"))

    assert revenue == Decimal("1300")
    assert expenses == Decimal("775")
    assert gross_profit == Decimal("525")
    assert margin.value == Decimal("40.38461538461538461538461538")
    assert roi.value == Decimal("105.00")


def test_dashboard_formulas_return_division_flag_on_zero_denominator() -> None:
    ratio = DashboardFormulasService.ratio(Decimal("100"), Decimal("0"))
    delta_pct = DashboardFormulasService.delta_pct(Decimal("100"), Decimal("0"))

    assert ratio.value is None
    assert ratio.calculation_flags == ["division_by_zero"]
    assert delta_pct.value is None
    assert delta_pct.calculation_flags == ["division_by_zero"]
