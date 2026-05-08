"""
Facade для summary-first Dashboard v2 Slice 1.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.models.sales_data import SalesData
from app.models.wb_account import WBAccount
from app.models.wb_advert_stats import WBAdvertStats
from app.schemas.dashboard import (
    DashboardChangeItem,
    DashboardHeroSummary,
    DashboardKpiCard,
    DashboardKpiSummaryResponse,
    DashboardPeriod,
    DashboardPriorityAction,
    DashboardWhatChanged,
)
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_thresholds_service import DashboardThresholdsService
from app.services.wb_classification_audit_service import WBClassificationAuditService
from app.services.wb_finance_ledger import FINANCE_SOURCE_API
from app.services.wb_query_service import WBQueryService


def _zero_decimal() -> Decimal:
    return Decimal("0")


@dataclass
class PeriodMetrics:
    sold: Decimal
    returns: Decimal
    revenue: Decimal
    cost: Decimal
    commission: Decimal
    logistics: Decimal
    storage: Decimal
    advertising: Decimal
    acquiring: Decimal
    penalty: Decimal
    expenses: Decimal
    gross_profit: Decimal
    margin_pct: Decimal | None
    roi_pct: Decimal | None
    drr_pct: Decimal | None
    logistics_pct: Decimal | None
    returns_pct: Decimal | None


@dataclass(frozen=True)
class SalesRowContribution:
    row_date: date
    sale_value: Decimal
    return_value: Decimal
    revenue: Decimal
    cost: Decimal
    commission: Decimal
    logistics: Decimal
    storage: Decimal
    acquiring: Decimal
    penalty: Decimal
    gross_profit: Decimal


@dataclass
class PeriodMetricTotals:
    sold: Decimal = field(default_factory=_zero_decimal)
    returns: Decimal = field(default_factory=_zero_decimal)
    cost: Decimal = field(default_factory=_zero_decimal)
    commission: Decimal = field(default_factory=_zero_decimal)
    logistics: Decimal = field(default_factory=_zero_decimal)
    storage: Decimal = field(default_factory=_zero_decimal)
    acquiring: Decimal = field(default_factory=_zero_decimal)
    penalty: Decimal = field(default_factory=_zero_decimal)

    def add_contribution(self, contribution: SalesRowContribution) -> None:
        self.sold += contribution.sale_value
        self.returns += contribution.return_value
        self.cost += contribution.cost
        self.commission += contribution.commission
        self.logistics += contribution.logistics
        self.storage += contribution.storage
        self.acquiring += contribution.acquiring
        self.penalty += contribution.penalty

    def to_period_metrics(self, advertising: Decimal) -> PeriodMetrics:
        revenue = DashboardFormulasService.revenue(self.sold, self.returns)
        expenses = DashboardFormulasService.expenses(
            cost=self.cost,
            commission=self.commission,
            logistics=self.logistics,
            storage=self.storage,
            advertising=advertising,
            acquiring=self.acquiring,
            penalty=self.penalty,
        )
        gross_profit = DashboardFormulasService.gross_profit(revenue, expenses)
        margin_pct = DashboardFormulasService.ratio(gross_profit, revenue).value
        roi_pct = DashboardFormulasService.ratio(gross_profit, self.cost).value
        drr_pct = DashboardFormulasService.ratio(advertising, revenue).value
        logistics_pct = DashboardFormulasService.ratio(self.logistics, revenue).value
        returns_pct = DashboardFormulasService.ratio(self.returns, revenue).value

        return PeriodMetrics(
            sold=self.sold,
            returns=self.returns,
            revenue=revenue,
            cost=self.cost,
            commission=self.commission,
            logistics=self.logistics,
            storage=self.storage,
            advertising=advertising,
            acquiring=self.acquiring,
            penalty=self.penalty,
            expenses=expenses,
            gross_profit=gross_profit,
            margin_pct=margin_pct,
            roi_pct=roi_pct,
            drr_pct=drr_pct,
            logistics_pct=logistics_pct,
            returns_pct=returns_pct,
        )


class DashboardKpiFacade:
    """Сборка first-screen payload для dashboard v2."""

    CARD_CONFIG = [
        ("gross_profit", "Валовая прибыль", "GrossProfit = Revenue - Expenses", True),
        ("margin_pct", "Маржа %", "Margin = GrossProfit / Revenue", True),
        ("roi_pct", "ROI %", "ROI = GrossProfit / Cost", True),
        ("drr_pct", "ДРР %", "DRR = Advertising / Revenue", False),
        ("logistics_pct", "Логистика %", "LogisticsShare = Logistics / Revenue", False),
        ("returns_pct", "Возвраты %", "ReturnsShare = Returns / Revenue", False),
    ]

    @classmethod
    def build_summary(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> DashboardKpiSummaryResponse:
        previous_period = cls._build_previous_period(period_from, period_to)
        current = cls._calculate_period_metrics(
            db,
            user_id=user_id,
            period_from=period_from,
            period_to=period_to,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )
        previous = cls._calculate_period_metrics(
            db,
            user_id=user_id,
            period_from=previous_period.from_date,
            period_to=previous_period.to_date,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )
        threshold_config = DashboardThresholdsService.get_config(db, user_id)
        segmentation = WBQueryService.get_dashboard_segmentation_metadata(
            db=db,
            user_id=user_id,
            date_from=period_from,
            date_to=period_to,
            wb_account_id=wb_account_id,
            requested_segment=delivery_type,
        )
        classification_audit = WBClassificationAuditService.build_audit(
            db,
            user_id=user_id,
            date_from=period_from,
            date_to=period_to,
            wb_account_id=wb_account_id,
        )

        return cls.build_summary_from_metrics(
            period_from=period_from,
            period_to=period_to,
            previous_period=previous_period,
            current=current,
            previous=previous,
            threshold_config=threshold_config,
            segmentation=segmentation,
            classification_audit=classification_audit,
        )

    @classmethod
    def build_summary_from_metrics(
        cls,
        *,
        period_from: date,
        period_to: date,
        previous_period: DashboardPeriod,
        current: PeriodMetrics,
        previous: PeriodMetrics,
        threshold_config: Any,
        segmentation: Any,
        classification_audit: Any,
    ) -> DashboardKpiSummaryResponse:
        cards = cls._build_cards(current=current, previous=previous, threshold_config=threshold_config)
        hero_summary = cls._build_hero_summary(current=current, previous=previous, cards=cards)
        what_changed = cls._build_what_changed(cards)
        priority_actions = cls._build_priority_actions(cards)

        return DashboardKpiSummaryResponse(
            period=DashboardPeriod.model_validate({"from": period_from, "to": period_to}),
            previous_period=previous_period,
            hero_summary=hero_summary,
            what_changed=what_changed,
            priority_actions=priority_actions,
            cards=cards,
            segmentation=segmentation,
            classification_audit=classification_audit,
        )

    @staticmethod
    def _build_previous_period(period_from: date, period_to: date) -> DashboardPeriod:
        period_days = (period_to - period_from).days + 1
        previous_to = period_from - timedelta(days=1)
        previous_from = previous_to - timedelta(days=period_days - 1)
        return DashboardPeriod.model_validate({"from": previous_from, "to": previous_to})

    @classmethod
    def build_previous_period(cls, period_from: date, period_to: date) -> DashboardPeriod:
        return cls._build_previous_period(period_from, period_to)

    @classmethod
    def resolve_account_ids(cls, db: Session, user_id: int, wb_account_id: Optional[int]) -> list[int]:
        return cls._get_account_ids(db, user_id, wb_account_id)

    @classmethod
    def _get_account_ids(cls, db: Session, user_id: int, wb_account_id: Optional[int]) -> list[int]:
        query = db.query(WBAccount.id).filter(WBAccount.user_id == user_id)
        if wb_account_id is not None:
            query = query.filter(WBAccount.id == wb_account_id)
        return [account_id for (account_id,) in query.all()]

    @classmethod
    def fetch_canonical_sales_rows(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int],
        delivery_type: Optional[str],
    ) -> tuple[list[int], list[SalesData]]:
        account_ids = cls._get_account_ids(db, user_id, wb_account_id)
        if not account_ids:
            return [], []

        return account_ids, cls.fetch_canonical_sales_rows_for_accounts(
            db,
            user_id=user_id,
            account_ids=account_ids,
            period_from=period_from,
            period_to=period_to,
            delivery_type=delivery_type,
        )

    @classmethod
    def fetch_canonical_sales_rows_for_accounts(
        cls,
        db: Session,
        *,
        user_id: int,
        account_ids: list[int],
        period_from: date,
        period_to: date,
        delivery_type: Optional[str],
    ) -> list[SalesData]:
        sales_query = db.query(SalesData).filter(
            SalesData.user_id == user_id,
            SalesData.sale_dt >= period_from,
            SalesData.sale_dt <= period_to,
            SalesData.wb_account_id.in_(account_ids),
        )
        if delivery_type:
            sales_query = sales_query.filter(SalesData.delivery_type == delivery_type)

        sales_query = cls.apply_canonical_pnl_filter(
            db,
            sales_query,
            account_ids=account_ids,
            period_from=period_from,
            period_to=period_to,
        )
        return sales_query.all()

    @classmethod
    def _calculate_period_metrics(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int],
        delivery_type: Optional[str],
    ) -> PeriodMetrics:
        account_ids, sales_rows = cls.fetch_canonical_sales_rows(
            db,
            user_id=user_id,
            period_from=period_from,
            period_to=period_to,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )
        if not account_ids:
            return cls._empty_period_metrics()

        advertising = DashboardFormulasService.to_decimal(
            db.query(func.sum(WBAdvertStats.spend)).filter(
                WBAdvertStats.user_id == user_id,
                WBAdvertStats.wb_account_id.in_(account_ids),
                WBAdvertStats.date >= period_from,
                WBAdvertStats.date <= period_to,
            ).scalar()
        )

        return cls.build_period_metrics_from_rows(sales_rows, advertising)

    @classmethod
    def build_period_metrics_from_rows(
        cls,
        sales_rows: Iterable[SalesData],
        advertising: Decimal,
    ) -> PeriodMetrics:
        totals = PeriodMetricTotals()
        for row in sales_rows:
            totals.add_contribution(cls.build_sales_row_contribution(row))

        return totals.to_period_metrics(advertising)

    @classmethod
    def calculate_period_metrics(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        wb_account_id: Optional[int],
        delivery_type: Optional[str],
    ) -> PeriodMetrics:
        return cls._calculate_period_metrics(
            db,
            user_id=user_id,
            period_from=period_from,
            period_to=period_to,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )

    @staticmethod
    def _empty_period_metrics() -> PeriodMetrics:
        return PeriodMetrics(
            sold=Decimal("0"),
            returns=Decimal("0"),
            revenue=Decimal("0"),
            cost=Decimal("0"),
            commission=Decimal("0"),
            logistics=Decimal("0"),
            storage=Decimal("0"),
            advertising=Decimal("0"),
            acquiring=Decimal("0"),
            penalty=Decimal("0"),
            expenses=Decimal("0"),
            gross_profit=Decimal("0"),
            margin_pct=None,
            roi_pct=None,
            drr_pct=None,
            logistics_pct=None,
            returns_pct=None,
        )

    @staticmethod
    def _row_operation_type(row: SalesData) -> str:
        return str(getattr(row, "operation_type", "") or "").lower()

    @classmethod
    def build_sales_row_contribution(cls, row: SalesData) -> SalesRowContribution:
        op_type = cls._row_operation_type(row)
        payment_reason = str(getattr(row, "payment_reason", "") or "")
        document_type = str(getattr(row, "document_type", "") or "")
        price = DashboardFormulasService.to_decimal(getattr(row, "price", None))
        quantity = abs(int(getattr(row, "quantity", 0) or 0)) or 1
        gross_value = price * quantity

        is_sale = cls._is_sale_row(op_type, payment_reason, document_type, row)
        is_return = cls._is_return_row(op_type, payment_reason, document_type, row)

        sale_value = gross_value if is_sale else Decimal("0")
        return_value = gross_value if is_return else Decimal("0")
        revenue = sale_value - return_value

        cost = Decimal("0")
        if is_sale or is_return:
            # В sales_data cost_price хранится как сумма по строке операции.
            cost_value = DashboardFormulasService.to_decimal(getattr(row, "cost_price", None))
            cost = -cost_value if is_return else cost_value

        commission = Decimal("0")
        if is_sale or is_return:
            sign = Decimal("-1") if is_return else Decimal("1")
            commission += sign * cls._row_marketplace_commission_value(row, gross_value)
        elif cls._is_commission_row(op_type, is_sale, is_return):
            commission += DashboardFormulasService.to_decimal(getattr(row, "commission", None))
        if not (is_sale or is_return) and cls._is_commission_adjustment_row(op_type):
            commission += DashboardFormulasService.to_decimal(getattr(row, "cashback_commission_change", None))

        logistics = (
            DashboardFormulasService.to_decimal(getattr(row, "logistics", None))
            if cls._is_logistics_row(op_type, is_sale, is_return)
            else Decimal("0")
        )
        storage = DashboardFormulasService.to_decimal(getattr(row, "storage_fee", None)) if cls._is_storage_row(op_type) else Decimal("0")
        acquiring = Decimal("0")
        if cls._is_acquiring_row(op_type, is_sale, is_return):
            acquiring_value = DashboardFormulasService.to_decimal(getattr(row, "acquiring_fee", None))
            acquiring = -abs(acquiring_value) if is_return else acquiring_value

        penalty = abs(DashboardFormulasService.to_decimal(getattr(row, "penalty", None))) if cls._is_penalty_row(op_type) else Decimal("0")
        if cls._is_pnl_included(row) and cls._is_deduction_row(op_type):
            penalty += abs(DashboardFormulasService.to_decimal(getattr(row, "deduction", None)))
        if cls._is_pnl_included(row) and cls._is_additional_payment_row(op_type):
            penalty -= DashboardFormulasService.to_decimal(getattr(row, "additional_payment", None))

        gross_profit = revenue - (cost + commission + logistics + storage + acquiring + penalty)
        return SalesRowContribution(
            row_date=row.sale_dt,
            sale_value=sale_value,
            return_value=return_value,
            revenue=revenue,
            cost=cost,
            commission=commission,
            logistics=logistics,
            storage=storage,
            acquiring=acquiring,
            penalty=penalty,
            gross_profit=gross_profit,
        )

    @classmethod
    def apply_canonical_pnl_filter(
        cls,
        db: Session,
        sales_query: Any,
        *,
        account_ids: list[int],
        period_from: date,
        period_to: date,
    ) -> Any:
        """Оставляет один канонический источник PnL для каждой даты аккаунта.

        После перехода на Finance API в БД могут временно сосуществовать старые
        legacy-строки и новые finance-строки за тот же день. Если за день есть
        Finance API ledger, PnL должен считать только его.
        """
        finance_dates = (
            db.query(
                SalesData.wb_account_id.label("finance_wb_account_id"),
                SalesData.sale_dt.label("finance_sale_dt"),
            )
            .filter(
                SalesData.wb_account_id.in_(account_ids),
                SalesData.sale_dt >= period_from,
                SalesData.sale_dt <= period_to,
                SalesData.source_api == FINANCE_SOURCE_API,
            )
            .distinct()
            .subquery()
        )

        return (
            sales_query.outerjoin(
                finance_dates,
                and_(
                    SalesData.wb_account_id == finance_dates.c.finance_wb_account_id,
                    SalesData.sale_dt == finance_dates.c.finance_sale_dt,
                ),
            )
            .filter(SalesData.is_pnl_included.is_(True))
            .filter(
                or_(
                    finance_dates.c.finance_wb_account_id.is_(None),
                    SalesData.source_api == FINANCE_SOURCE_API,
                )
            )
        )

    @staticmethod
    def _row_for_pay_value(row: SalesData, gross_value: Decimal) -> Decimal:
        for_pay = DashboardFormulasService.to_decimal(getattr(row, "for_pay_amount", None))
        if for_pay != Decimal("0"):
            return abs(for_pay)

        commission = DashboardFormulasService.to_decimal(getattr(row, "commission", None))
        cashback = DashboardFormulasService.to_decimal(getattr(row, "cashback_commission_change", None))
        if commission != Decimal("0") or cashback != Decimal("0"):
            return gross_value - commission - cashback
        return gross_value

    @staticmethod
    def _row_marketplace_commission_value(row: SalesData, gross_value: Decimal) -> Decimal:
        for_pay = DashboardFormulasService.to_decimal(getattr(row, "for_pay_amount", None))
        acquiring = abs(DashboardFormulasService.to_decimal(getattr(row, "acquiring_fee", None)))
        if for_pay != Decimal("0"):
            commission = gross_value - abs(for_pay) - acquiring
            return commission if commission > Decimal("0") else Decimal("0")

        commission = DashboardFormulasService.to_decimal(getattr(row, "commission", None))
        cashback = DashboardFormulasService.to_decimal(getattr(row, "cashback_commission_change", None))
        return abs(commission + cashback)

    @staticmethod
    def _is_sale_row(op_type: str, payment_reason: str, document_type: str, row: SalesData) -> bool:
        return (
            op_type in {"sale", "sale_inferred"}
            or (payment_reason == "Продажа" and document_type == "Продажа")
            or (not op_type and (getattr(row, "quantity", 0) or 0) > 0)
        )

    @staticmethod
    def _is_return_row(op_type: str, payment_reason: str, document_type: str, row: SalesData) -> bool:
        return (
            op_type in {"return", "возврат"}
            or (payment_reason == "Возврат" and document_type == "Возврат")
            or (not op_type and (getattr(row, "quantity", 0) or 0) < 0)
        )

    @staticmethod
    def _is_commission_row(op_type: str, is_sale: bool, is_return: bool) -> bool:
        return is_sale or is_return or op_type in {"commission", "sales_correction"}

    @staticmethod
    def _is_commission_adjustment_row(op_type: str) -> bool:
        return op_type in {"sale", "return", "loyalty_discount_compensation", "sales_correction"}

    @staticmethod
    def _is_logistics_row(op_type: str, is_sale: bool, is_return: bool) -> bool:
        return is_sale or is_return or op_type in {
            "logistics_delivery",
            "logistics_return",
            "logistics_correction",
            "paid_acceptance",
            "acceptance",
            "acceptance_recalc",
        }

    @staticmethod
    def _is_storage_row(op_type: str) -> bool:
        return op_type in {"sale", "return", "storage"}

    @staticmethod
    def _is_acquiring_row(op_type: str, is_sale: bool, is_return: bool) -> bool:
        return is_sale or is_return or op_type in {"acquiring"}

    @staticmethod
    def _is_penalty_row(op_type: str) -> bool:
        return op_type in {"sale", "return", "penalty"}

    @staticmethod
    def _is_deduction_row(op_type: str) -> bool:
        return op_type not in {"", "other", "unknown", "unclassified_money_flow"}

    @staticmethod
    def _is_additional_payment_row(op_type: str) -> bool:
        return op_type not in {"", "other", "unknown", "unclassified_money_flow"}

    @staticmethod
    def _is_pnl_included(row: SalesData) -> bool:
        value = getattr(row, "is_pnl_included", True)
        return True if value is None else bool(value)

    @classmethod
    def _build_cards(
        cls,
        *,
        current: PeriodMetrics,
        previous: PeriodMetrics,
        threshold_config: Any,
    ) -> list[DashboardKpiCard]:
        cards: list[DashboardKpiCard] = []
        for key, label, formula, higher_is_better in cls.CARD_CONFIG:
            current_value = getattr(current, key)
            previous_value = getattr(previous, key)
            delta = DashboardFormulasService.delta(current_value or Decimal("0"), previous_value)
            delta_pct = DashboardFormulasService.delta_pct(current_value or Decimal("0"), previous_value)
            meaning = DashboardThresholdsService.delta_meaning(delta.value, higher_is_better=higher_is_better)

            if key == "margin_pct":
                status = DashboardThresholdsService.classify_desc(current_value, threshold_config.margin_warn, threshold_config.margin_critical)
            elif key == "drr_pct":
                status = DashboardThresholdsService.classify_asc(current_value, threshold_config.drr_warn, threshold_config.drr_critical)
            elif key == "returns_pct":
                status = DashboardThresholdsService.classify_asc(current_value, threshold_config.returns_warn, threshold_config.returns_critical)
            elif key == "logistics_pct":
                status = DashboardThresholdsService.classify_asc(current_value, threshold_config.logistics_warn, threshold_config.logistics_critical)
            else:
                status = "ok" if (current_value or Decimal("0")) >= 0 else "critical"

            flags = DashboardFormulasService.collect_flags(delta, delta_pct)
            if current_value is None and "division_by_zero" not in flags:
                flags.append("division_by_zero")
            cards.append(
                DashboardKpiCard(
                    key=key,
                    label=label,
                    current=DashboardFormulasService.to_string(current_value),
                    previous=DashboardFormulasService.to_string(previous_value),
                    delta_abs=DashboardFormulasService.to_string(delta.value),
                    delta_pct=DashboardFormulasService.to_string(delta_pct.value),
                    status=status,
                    meaning=meaning,
                    formula=formula,
                    calculation_flags=flags,
                )
            )
        return cards

    @classmethod
    def _build_hero_summary(cls, *, current: PeriodMetrics, previous: PeriodMetrics, cards: Iterable[DashboardKpiCard]) -> DashboardHeroSummary:
        gross_profit_card = next(card for card in cards if card.key == "gross_profit")
        margin_card = next(card for card in cards if card.key == "margin_pct")
        roi_card = next(card for card in cards if card.key == "roi_pct")
        risk_card = next((card for card in cards if card.status in {"critical", "warn"} and card.key != "gross_profit"), None)

        delta_value = DashboardFormulasService.delta(current.gross_profit, previous.gross_profit)
        delta_pct = DashboardFormulasService.delta_pct(current.gross_profit, previous.gross_profit)
        trend_word = "выросла" if (delta_value.value or Decimal("0")) > 0 else "снизилась" if (delta_value.value or Decimal("0")) < 0 else "не изменилась"

        if risk_card is None:
            summary = f"Прибыль {trend_word}, явных зон риска по ключевым KPI не найдено."
            status = gross_profit_card.status
        else:
            summary = f"Прибыль {trend_word}, главный риск периода: {risk_card.label.lower()}."
            status = risk_card.status if risk_card.status != "ok" else gross_profit_card.status

        return DashboardHeroSummary(
            gross_profit=gross_profit_card.current,
            margin_pct=margin_card.current,
            roi_pct=roi_card.current,
            delta_abs=DashboardFormulasService.to_string(delta_value.value),
            delta_pct=DashboardFormulasService.to_string(delta_pct.value),
            status=status,
            summary=summary,
            calculation_flags=DashboardFormulasService.collect_flags(delta_value, delta_pct),
        )

    @classmethod
    def _build_what_changed(cls, cards: Iterable[DashboardKpiCard]) -> DashboardWhatChanged:
        improved: list[DashboardChangeItem] = []
        worsened: list[DashboardChangeItem] = []
        for card in cards:
            item = DashboardChangeItem(
                key=card.key,
                label=card.label,
                value=card.delta_abs,
                pct=card.delta_pct,
                meaning=card.meaning,
            )
            if card.meaning == "improved" and card.delta_abs is not None:
                improved.append(item)
            elif card.meaning == "worsened" and card.delta_abs is not None:
                worsened.append(item)

        improved = sorted(improved, key=lambda item: abs(Decimal(item.value or "0")), reverse=True)[:3]
        worsened = sorted(worsened, key=lambda item: abs(Decimal(item.value or "0")), reverse=True)[:3]
        return DashboardWhatChanged(improved=improved, worsened=worsened)

    @classmethod
    def _build_priority_actions(cls, cards: Iterable[DashboardKpiCard]) -> list[DashboardPriorityAction]:
        actions: list[DashboardPriorityAction] = []
        for card in cards:
            if card.status == "critical":
                actions.append(
                    DashboardPriorityAction(
                        title=f"Критично: {card.label}",
                        description=f"Проверьте показатель {card.label.lower()} и найдите источник ухудшения.",
                        severity="critical",
                        source_key=card.key,
                    )
                )
            elif card.status == "warn":
                actions.append(
                    DashboardPriorityAction(
                        title=f"Нужно внимание: {card.label}",
                        description=f"Оцените динамику метрики {card.label.lower()} относительно прошлого периода.",
                        severity="warn",
                        source_key=card.key,
                    )
                )

        if not actions:
            actions.append(
                DashboardPriorityAction(
                    title="Период без критичных сигналов",
                    description="Проверьте динамику прибыли и подготовьте следующий шаг роста по SKU и рекламе.",
                    severity="ok",
                    source_key="gross_profit",
                )
            )
        return actions[:3]
