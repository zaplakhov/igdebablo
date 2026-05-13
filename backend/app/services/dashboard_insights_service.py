"""
Детерминированные рекомендации для dashboard overview.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable, Optional

from app.schemas.dashboard import (
    DashboardAdsMiniPnlResponse,
    DashboardExpenseStructureResponse,
    DashboardKpiCard,
    DashboardKpiSummaryResponse,
    DashboardPriorityAction,
    DashboardPriorityEvidence,
    DashboardProfitWaterfallResponse,
    DashboardSalesDynamicsResponse,
    DashboardTopLeaksItem,
    DashboardTopLeaksResponse,
)


class DashboardInsightsService:
    """Строит конкретные next-best-actions из уже посчитанного overview payload."""

    ROOT_CAUSE_PRIORITY = {
        "margin_pct": 0,
        "logistics_pct": 1,
        "drr_pct": 2,
        "returns_pct": 3,
        "roi_pct": 4,
        "gross_profit": 5,
    }
    SEVERITY_PRIORITY = {"critical": 0, "warn": 1, "ok": 2}

    @classmethod
    def build_priority_actions(
        cls,
        *,
        summary: DashboardKpiSummaryResponse,
        waterfall: DashboardProfitWaterfallResponse,
        expense_structure: DashboardExpenseStructureResponse,
        top_leaks: DashboardTopLeaksResponse,
        ads_mini_pnl: DashboardAdsMiniPnlResponse,
        sales_dynamics: DashboardSalesDynamicsResponse,
    ) -> list[DashboardPriorityAction]:
        cards_by_key = {card.key: card for card in summary.cards}
        builders = {
            "margin_pct": cls._build_margin_action,
            "logistics_pct": cls._build_logistics_action,
            "drr_pct": cls._build_drr_action,
            "returns_pct": cls._build_returns_action,
            "roi_pct": cls._build_roi_action,
            "gross_profit": cls._build_profit_action,
        }

        actions: list[DashboardPriorityAction] = []
        for key, builder in builders.items():
            card = cards_by_key.get(key)
            if card is None or card.status not in {"critical", "warn"}:
                continue
            actions.append(
                builder(
                    card=card,
                    top_leaks=top_leaks,
                    waterfall=waterfall,
                    expense_structure=expense_structure,
                    ads_mini_pnl=ads_mini_pnl,
                    sales_dynamics=sales_dynamics,
                )
            )

        if not actions:
            gross_profit = cards_by_key.get("gross_profit")
            margin = cards_by_key.get("margin_pct")
            return [cls._build_no_risk_action(gross_profit=gross_profit, margin=margin)]

        actions.sort(
            key=lambda action: (
                cls.SEVERITY_PRIORITY.get(action.severity, 2),
                cls.ROOT_CAUSE_PRIORITY.get(action.source_key, 99),
            )
        )
        return actions[:3]

    @classmethod
    def _build_margin_action(
        cls,
        *,
        card: DashboardKpiCard,
        top_leaks: DashboardTopLeaksResponse,
        waterfall: DashboardProfitWaterfallResponse,
        expense_structure: DashboardExpenseStructureResponse,
        ads_mini_pnl: DashboardAdsMiniPnlResponse,
        sales_dynamics: DashboardSalesDynamicsResponse,
    ) -> DashboardPriorityAction:
        del expense_structure, ads_mini_pnl, sales_dynamics
        sku_items = cls._rank_items_by_low_margin(top_leaks.items)[:3]
        worst_factor = cls._worst_waterfall_factor(waterfall)
        evidence = cls._base_metric_evidence(card, percent_points=True)
        evidence.extend(cls._sku_evidence(sku_items))
        if worst_factor is not None:
            evidence.append(
                DashboardPriorityEvidence(
                    label="Главный фактор прибыли",
                    value=f"{worst_factor.label}: {cls._format_signed_money(worst_factor.impact)}",
                    tone="critical" if cls._decimal(worst_factor.impact) < 0 else "warn",
                )
            )

        sku_text = cls._sku_list(sku_items)
        description = (
            f"Маржа ниже целевого диапазона. Начните с SKU {sku_text}: по ним виден худший вклад в прибыль."
            if sku_items
            else "Маржа ниже целевого диапазона, но проблемные SKU пока определяются с низкой уверенностью."
        )

        return DashboardPriorityAction(
            title="Маржа просела: разберите SKU, где прибыль съедают расходы",
            description=description,
            severity=card.status,
            source_key=card.key,
            evidence=evidence[:4],
            steps=[
                "Откройте таблицу SKU ниже и начните с товаров с самой низкой маржей.",
                "По первым SKU проверьте цену, себестоимость, комиссию WB и логистику в отчете.",
                "Не масштабируйте рекламой SKU с отрицательной или околонулевой маржей до корректировки экономики.",
            ],
            impact=f"Главный риск периода сконцентрирован в SKU: {sku_text}." if sku_items else None,
            confidence="high" if sku_items and worst_factor is not None else "medium" if sku_items else "low",
        )

    @classmethod
    def _build_logistics_action(
        cls,
        *,
        card: DashboardKpiCard,
        top_leaks: DashboardTopLeaksResponse,
        waterfall: DashboardProfitWaterfallResponse,
        expense_structure: DashboardExpenseStructureResponse,
        ads_mini_pnl: DashboardAdsMiniPnlResponse,
        sales_dynamics: DashboardSalesDynamicsResponse,
    ) -> DashboardPriorityAction:
        del waterfall, ads_mini_pnl, sales_dynamics
        sku_items = cls._rank_items_by_metric(top_leaks.items, "logistics_pct")[:3]
        logistics_row = cls._expense_row(expense_structure, "logistics")
        evidence = cls._base_metric_evidence(card, percent_points=True)
        if logistics_row is not None:
            evidence.append(
                DashboardPriorityEvidence(
                    label="Логистика в расходах",
                    value=f"{cls._format_percent(logistics_row.current_pct_revenue)} от выручки, {cls._format_signed_money(logistics_row.delta_rub)} к периоду",
                    tone=logistics_row.status,
                )
            )
        evidence.extend(cls._sku_evidence(sku_items, metric_key="logistics_pct", metric_label="SKU с высокой логистикой"))

        sku_text = cls._sku_list(sku_items)
        return DashboardPriorityAction(
            title="Логистика растет быстрее выручки",
            description=(
                f"Проверьте SKU {sku_text}: у них самая высокая доля логистики среди проблемных товаров."
                if sku_items
                else "Доля логистики выше цели, но на уровне SKU пока недостаточно данных для точного источника."
            ),
            severity=card.status,
            source_key=card.key,
            evidence=evidence[:4],
            steps=[
                "Сравните проблемные SKU по FBO/FBS и проверьте, где логистика стала непропорциональной цене.",
                "Проверьте габариты, упаковку, приемку и возвратную логистику по первым SKU.",
                "Для SKU с высокой логистикой пересчитайте минимальную цену или временно снизьте рекламный трафик.",
            ],
            impact=f"Логистика сильнее всего давит на SKU: {sku_text}." if sku_items else None,
            confidence="high" if sku_items and logistics_row is not None else "medium" if sku_items else "low",
        )

    @classmethod
    def _build_drr_action(
        cls,
        *,
        card: DashboardKpiCard,
        top_leaks: DashboardTopLeaksResponse,
        waterfall: DashboardProfitWaterfallResponse,
        expense_structure: DashboardExpenseStructureResponse,
        ads_mini_pnl: DashboardAdsMiniPnlResponse,
        sales_dynamics: DashboardSalesDynamicsResponse,
    ) -> DashboardPriorityAction:
        del waterfall, expense_structure, sales_dynamics
        sku_items = cls._rank_items_by_metric(top_leaks.items, "drr_pct")[:3]
        evidence = cls._base_metric_evidence(card, percent_points=True)
        evidence.append(
            DashboardPriorityEvidence(
                label="Рекламные расходы",
                value=f"{cls._format_money(ads_mini_pnl.totals.ad_spend)}, вклад в прибыль {cls._format_signed_money(ads_mini_pnl.totals.profit_contribution)}",
                tone=card.status if ads_mini_pnl.has_data else "warn",
            )
        )
        evidence.extend(cls._sku_evidence(sku_items, metric_key="drr_pct", metric_label="SKU с высоким ДРР"))

        sku_text = cls._sku_list(sku_items)
        return DashboardPriorityAction(
            title="Реклама съедает маржу",
            description=(
                f"Сначала ограничьте кампании по SKU {sku_text}: высокий ДРР совпадает с низкой прибыльностью."
                if sku_items
                else "ДРР выше цели. Сначала разделите кампании на прибыльные и убыточные SKU."
            ),
            severity=card.status,
            source_key=card.key,
            evidence=evidence[:4],
            steps=[
                "Снизьте ставки или поставьте на паузу SKU, где ДРР выше маржи.",
                "Перенесите бюджет в SKU с положительной прибылью и приемлемой логистикой.",
                "После изменения ставок проверьте прибыль, а не только выручку и клики.",
            ],
            impact=f"Рекламный риск заметнее всего в SKU: {sku_text}." if sku_items else None,
            confidence="high" if sku_items and ads_mini_pnl.has_data else "medium" if ads_mini_pnl.has_data else "low",
        )

    @classmethod
    def _build_returns_action(
        cls,
        *,
        card: DashboardKpiCard,
        top_leaks: DashboardTopLeaksResponse,
        waterfall: DashboardProfitWaterfallResponse,
        expense_structure: DashboardExpenseStructureResponse,
        ads_mini_pnl: DashboardAdsMiniPnlResponse,
        sales_dynamics: DashboardSalesDynamicsResponse,
    ) -> DashboardPriorityAction:
        del waterfall, expense_structure, ads_mini_pnl, sales_dynamics
        sku_items = cls._rank_items_by_metric(top_leaks.items, "returns_pct")[:3]
        evidence = cls._base_metric_evidence(card, percent_points=True)
        evidence.extend(cls._sku_evidence(sku_items, metric_key="returns_pct", metric_label="SKU с возвратами"))

        sku_text = cls._sku_list(sku_items)
        return DashboardPriorityAction(
            title="Возвраты забирают прибыль",
            description=(
                f"Проверьте SKU {sku_text}: по ним доля возвратов выглядит самой рискованной."
                if sku_items
                else "Доля возвратов выше цели, но система пока не видит надежного SKU-источника."
            ),
            severity=card.status,
            source_key=card.key,
            evidence=evidence[:4],
            steps=[
                "Проверьте карточки, размеры, комплектацию и отзывы по SKU с высокой долей возвратов.",
                "Сверьте, не растет ли возвратная логистика именно по этим товарам.",
                "Для спорных SKU пересчитайте экономику с учетом повторной доставки и потери маржи.",
            ],
            impact=f"Возвраты сильнее всего заметны в SKU: {sku_text}." if sku_items else None,
            confidence="high" if sku_items else "low",
        )

    @classmethod
    def _build_roi_action(
        cls,
        *,
        card: DashboardKpiCard,
        top_leaks: DashboardTopLeaksResponse,
        waterfall: DashboardProfitWaterfallResponse,
        expense_structure: DashboardExpenseStructureResponse,
        ads_mini_pnl: DashboardAdsMiniPnlResponse,
        sales_dynamics: DashboardSalesDynamicsResponse,
    ) -> DashboardPriorityAction:
        del waterfall, expense_structure, ads_mini_pnl, sales_dynamics
        sku_items = cls._rank_items_by_low_margin(top_leaks.items)[:3]
        evidence = cls._base_metric_evidence(card, percent_points=True)
        evidence.extend(cls._sku_evidence(sku_items))
        sku_text = cls._sku_list(sku_items)
        return DashboardPriorityAction(
            title="ROI ниже цели: деньги в товаре работают слабее",
            description=(
                f"Начните с SKU {sku_text}: у них слабая отдача прибыли относительно затрат."
                if sku_items
                else "ROI ниже цели. Проверьте себестоимость и расходы до масштабирования продаж."
            ),
            severity=card.status,
            source_key=card.key,
            evidence=evidence[:4],
            steps=[
                "Проверьте себестоимость и минимальную прибыль по SKU с низкой маржей.",
                "Остановите рост остатков по SKU, где прибыль не покрывает расходы.",
                "Сравните цену, комиссию, логистику и рекламу до следующей закупки.",
            ],
            impact=f"ROI проседает в SKU: {sku_text}." if sku_items else None,
            confidence="high" if sku_items else "medium",
        )

    @classmethod
    def _build_profit_action(
        cls,
        *,
        card: DashboardKpiCard,
        top_leaks: DashboardTopLeaksResponse,
        waterfall: DashboardProfitWaterfallResponse,
        expense_structure: DashboardExpenseStructureResponse,
        ads_mini_pnl: DashboardAdsMiniPnlResponse,
        sales_dynamics: DashboardSalesDynamicsResponse,
    ) -> DashboardPriorityAction:
        del expense_structure, ads_mini_pnl
        sku_items = cls._rank_items_by_profit(top_leaks.items)[:3]
        worst_factor = cls._worst_waterfall_factor(waterfall)
        negative_days = [
            item for item in sales_dynamics.series
            if cls._decimal(item.gross_profit) < Decimal("0")
        ]
        evidence = cls._base_metric_evidence(card, percent_points=False)
        evidence.extend(cls._sku_evidence(sku_items))
        if worst_factor is not None:
            evidence.append(
                DashboardPriorityEvidence(
                    label="Фактор падения",
                    value=f"{worst_factor.label}: {cls._format_signed_money(worst_factor.impact)}",
                    tone="critical",
                )
            )
        if negative_days:
            evidence.append(
                DashboardPriorityEvidence(
                    label="Убыточные дни",
                    value=f"{len(negative_days)} за выбранный период",
                    tone="critical",
                )
            )

        sku_text = cls._sku_list(sku_items)
        return DashboardPriorityAction(
            title="Прибыль просела: найдите главный денежный провал",
            description=(
                f"Сначала разберите SKU {sku_text} и фактор {worst_factor.label.lower() if worst_factor else 'расходов'}."
                if sku_items
                else "Прибыль просела, но данных по SKU недостаточно. Начните с факторной декомпозиции расходов."
            ),
            severity=card.status,
            source_key=card.key,
            evidence=evidence[:4],
            steps=[
                "Разберите самый отрицательный фактор waterfall и проверьте первичные строки отчета WB.",
                "Сравните SKU с худшей прибылью с прошлым периодом по цене, логистике и рекламе.",
                "Отложите масштабирование, пока первые причины падения прибыли не подтверждены цифрами.",
            ],
            impact=f"Денежный провал заметнее всего в SKU: {sku_text}." if sku_items else None,
            confidence="high" if sku_items and worst_factor is not None else "medium",
        )

    @classmethod
    def _build_no_risk_action(
        cls,
        *,
        gross_profit: Optional[DashboardKpiCard],
        margin: Optional[DashboardKpiCard],
    ) -> DashboardPriorityAction:
        evidence: list[DashboardPriorityEvidence] = []
        if gross_profit is not None:
            evidence.extend(cls._base_metric_evidence(gross_profit, percent_points=False)[:1])
        if margin is not None:
            evidence.extend(cls._base_metric_evidence(margin, percent_points=True)[:1])
        return DashboardPriorityAction(
            title="Критичных сигналов нет: ищите точки роста",
            description="Ключевые KPI в допустимом диапазоне. Следующий шаг — масштабировать товары с устойчивой маржей.",
            severity="ok",
            source_key="gross_profit",
            evidence=evidence,
            steps=[
                "Отберите SKU с положительной маржей, низкими возвратами и контролируемой логистикой.",
                "Проверьте, где можно безопасно добавить рекламный бюджет без ухудшения ДРР.",
            ],
            impact="Фокус смещается с тушения рисков на аккуратное масштабирование прибыльных SKU.",
            confidence="medium",
        )

    @classmethod
    def _base_metric_evidence(cls, card: DashboardKpiCard, *, percent_points: bool) -> list[DashboardPriorityEvidence]:
        evidence: list[DashboardPriorityEvidence] = []
        if card.current is not None:
            evidence.append(
                DashboardPriorityEvidence(
                    label=card.label,
                    value=cls._format_percent(card.current) if percent_points else cls._format_money(card.current),
                    tone=card.status,
                )
            )
        if card.delta_abs is not None:
            value = cls._format_signed_pp(card.delta_abs) if percent_points else cls._format_signed_money(card.delta_abs)
            evidence.append(
                DashboardPriorityEvidence(
                    label="Изменение",
                    value=f"{value} к прошлому периоду",
                    tone=card.status,
                )
            )
        return evidence

    @classmethod
    def _sku_evidence(
        cls,
        items: list[DashboardTopLeaksItem],
        *,
        metric_key: str = "gross_profit",
        metric_label: str = "Проблемные SKU",
    ) -> list[DashboardPriorityEvidence]:
        if not items:
            return []
        evidence = [
            DashboardPriorityEvidence(
                label=metric_label,
                value=cls._sku_list(items),
                tone="critical" if any(item.status == "critical" for item in items) else "warn",
            )
        ]
        metric_values = [cls._decimal(getattr(item, metric_key) or "0") for item in items]
        if metric_key == "gross_profit":
            total = sum(metric_values, Decimal("0"))
            evidence.append(
                DashboardPriorityEvidence(
                    label="Их прибыль",
                    value=cls._format_signed_money(str(total)),
                    tone="critical" if total < 0 else "warn",
                )
            )
        else:
            max_value = max(metric_values) if metric_values else Decimal("0")
            evidence.append(
                DashboardPriorityEvidence(
                    label=metric_label,
                    value=f"до {cls._format_percent(str(max_value))}",
                    tone="critical" if any(item.status == "critical" for item in items) else "warn",
                )
            )
        return evidence

    @classmethod
    def _rank_items_by_low_margin(cls, items: Iterable[DashboardTopLeaksItem]) -> list[DashboardTopLeaksItem]:
        return sorted(
            [item for item in items if cls._has_sku_name(item)],
            key=lambda item: (cls._decimal(item.margin_pct), cls._decimal(item.gross_profit)),
        )

    @classmethod
    def _rank_items_by_profit(cls, items: Iterable[DashboardTopLeaksItem]) -> list[DashboardTopLeaksItem]:
        return sorted(
            [item for item in items if cls._has_sku_name(item)],
            key=lambda item: cls._decimal(item.gross_profit),
        )

    @classmethod
    def _rank_items_by_metric(cls, items: Iterable[DashboardTopLeaksItem], metric_key: str) -> list[DashboardTopLeaksItem]:
        return sorted(
            [item for item in items if cls._has_sku_name(item)],
            key=lambda item: cls._decimal(getattr(item, metric_key) or "0"),
            reverse=True,
        )

    @staticmethod
    def _has_sku_name(item: DashboardTopLeaksItem) -> bool:
        return bool((item.name or item.id).strip())

    @staticmethod
    def _expense_row(expense_structure: DashboardExpenseStructureResponse, key: str):
        return next((row for row in expense_structure.rows if row.key == key), None)

    @classmethod
    def _worst_waterfall_factor(cls, waterfall: DashboardProfitWaterfallResponse):
        negative_factors = [
            factor for factor in waterfall.factors
            if factor.key != "revenue" and cls._decimal(factor.impact) < 0
        ]
        if not negative_factors:
            return None
        return min(negative_factors, key=lambda factor: cls._decimal(factor.impact))

    @classmethod
    def _sku_list(cls, items: list[DashboardTopLeaksItem]) -> str:
        names = [item.name or item.id for item in items[:3]]
        return ", ".join(names) if names else "не определены"

    @staticmethod
    def _decimal(value: object) -> Decimal:
        if value is None:
            return Decimal("0")
        try:
            return Decimal(str(value))
        except (InvalidOperation, ValueError):
            return Decimal("0")

    @classmethod
    def _format_money(cls, value: object) -> str:
        amount = cls._decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return f"{int(amount):,}".replace(",", " ") + " ₽"

    @classmethod
    def _format_signed_money(cls, value: object) -> str:
        amount = cls._decimal(value)
        sign = "+" if amount > 0 else "-" if amount < 0 else ""
        return f"{sign}{cls._format_money(abs(amount))}"

    @classmethod
    def _format_percent(cls, value: object) -> str:
        amount = cls._decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        normalized = format(amount, "f").rstrip("0").rstrip(".")
        return f"{normalized}%"

    @classmethod
    def _format_signed_pp(cls, value: object) -> str:
        amount = cls._decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        sign = "+" if amount > 0 else "-" if amount < 0 else ""
        normalized = format(abs(amount), "f").rstrip("0").rstrip(".")
        return f"{sign}{normalized} п.п."
