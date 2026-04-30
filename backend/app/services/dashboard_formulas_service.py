"""
SSOT-формулы для Dashboard v2.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, List


ZERO = Decimal("0")
ONE_HUNDRED = Decimal("100")


@dataclass
class MetricValue:
    value: Decimal | None
    calculation_flags: List[str]


class DashboardFormulasService:
    """Единая точка расчета формул для dashboard v2."""

    @staticmethod
    def to_decimal(value: object | None) -> Decimal:
        if value is None or value == "":
            return ZERO
        return Decimal(str(value))

    @staticmethod
    def revenue(sold: Decimal, returns: Decimal) -> Decimal:
        return sold - returns

    @staticmethod
    def expenses(*, cost: Decimal, commission: Decimal, logistics: Decimal, storage: Decimal, advertising: Decimal, acquiring: Decimal, penalty: Decimal) -> Decimal:
        return cost + commission + logistics + storage + advertising + acquiring + penalty

    @staticmethod
    def gross_profit(revenue: Decimal, expenses: Decimal) -> Decimal:
        return revenue - expenses

    @staticmethod
    def ratio(numerator: Decimal, denominator: Decimal, *, multiplier: Decimal = ONE_HUNDRED) -> MetricValue:
        if denominator == ZERO:
            return MetricValue(value=None, calculation_flags=["division_by_zero"])
        return MetricValue(value=(numerator / denominator) * multiplier, calculation_flags=[])

    @staticmethod
    def delta(current: Decimal, previous: Decimal | None) -> MetricValue:
        if previous is None:
            return MetricValue(value=None, calculation_flags=["missing_comparison_base"])
        return MetricValue(value=current - previous, calculation_flags=[])

    @staticmethod
    def delta_pct(current: Decimal, previous: Decimal | None) -> MetricValue:
        if previous is None:
            return MetricValue(value=None, calculation_flags=["missing_comparison_base"])
        if previous == ZERO:
            if current == ZERO:
                return MetricValue(value=ZERO, calculation_flags=[])
            return MetricValue(value=None, calculation_flags=["division_by_zero"])
        return MetricValue(value=((current - previous) / abs(previous)) * ONE_HUNDRED, calculation_flags=[])

    @staticmethod
    def collect_flags(*metrics: MetricValue) -> List[str]:
        flags: list[str] = []
        for metric in metrics:
            for flag in metric.calculation_flags:
                if flag not in flags:
                    flags.append(flag)
        return flags

    @staticmethod
    def to_string(value: Decimal | None) -> str | None:
        if value is None:
            return None
        return format(value, "f")

    @staticmethod
    def non_null_values(values: Iterable[Decimal | None]) -> list[Decimal]:
        return [value for value in values if value is not None]
