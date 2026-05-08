"""
Сервис top leaks для dashboard v2.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.models.sales_data import SalesData
from app.models.wb_advert_stats import WBAdvertStats
from app.schemas.dashboard import DashboardTopLeaksItem, DashboardTopLeaksResponse, DashboardTrend
from app.services.dashboard_formulas_service import DashboardFormulasService
from app.services.dashboard_kpi_facade import DashboardKpiFacade
from app.services.dashboard_thresholds_service import DashboardThresholdsService


@dataclass
class LeakBucket:
    id: str
    name: str
    revenue: Decimal
    gross_profit: Decimal
    returns: Decimal
    logistics: Decimal
    ad_spend: Decimal
    trend: dict[date, Decimal]


class DashboardTopLeaksService:
    INVALID_SKU_KEYS = {"", "none", "null", "unknown", "nan", "0", "unknown-sku"}

    @classmethod
    def _sku_bucket_key(cls, row: SalesData) -> Optional[str]:
        raw_key = getattr(row, "sku", None) or getattr(row, "nm_id", None)
        key = str(raw_key or "").strip()
        if key.lower() in cls.INVALID_SKU_KEYS:
            return None
        return key

    @staticmethod
    def _has_diagnostic_value(bucket: LeakBucket) -> bool:
        return any(
            value != Decimal("0")
            for value in (
                bucket.revenue,
                bucket.gross_profit,
                bucket.returns,
                bucket.logistics,
                bucket.ad_spend,
            )
        )

    @classmethod
    def build_top_leaks(
        cls,
        db: Session,
        *,
        user_id: int,
        period_from: date,
        period_to: date,
        dimension: str,
        limit: int,
        offset: int,
        sort_field: str,
        sort_direction: str,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> DashboardTopLeaksResponse:
        account_ids, sales_rows = DashboardKpiFacade.fetch_canonical_sales_rows(
            db,
            user_id=user_id,
            period_from=period_from,
            period_to=period_to,
            wb_account_id=wb_account_id,
            delivery_type=delivery_type,
        )
        if not account_ids:
            return DashboardTopLeaksResponse(dimension=dimension, total=0, not_enough_data=True, items=[])

        ad_rows = db.query(WBAdvertStats).filter(
            WBAdvertStats.user_id == user_id,
            WBAdvertStats.wb_account_id.in_(account_ids),
            WBAdvertStats.date >= period_from,
            WBAdvertStats.date <= period_to,
        ).all()
        threshold_config = DashboardThresholdsService.get_config(db, user_id)

        return cls.build_top_leaks_from_rows(
            sales_rows=sales_rows,
            ad_rows=ad_rows,
            threshold_config=threshold_config,
            period_from=period_from,
            period_to=period_to,
            dimension=dimension,
            limit=limit,
            offset=offset,
            sort_field=sort_field,
            sort_direction=sort_direction,
        )

    @classmethod
    def build_top_leaks_from_rows(
        cls,
        *,
        sales_rows: list[SalesData],
        ad_rows: list[WBAdvertStats],
        threshold_config,
        period_from: date,
        period_to: date,
        dimension: str,
        limit: int,
        offset: int,
        sort_field: str,
        sort_direction: str,
    ) -> DashboardTopLeaksResponse:
        buckets: dict[str, LeakBucket] = {}
        advert_bucket_id_by_nm_id: dict[str, str] = {}

        for row in sales_rows:
            if dimension == "category":
                bucket_id = str(getattr(row, "category", None) or "unknown-category")
                bucket_name = bucket_id
            else:
                bucket_id = cls._sku_bucket_key(row)
                if bucket_id is None:
                    continue
                bucket_name = bucket_id
                nm_id_key = str(getattr(row, "nm_id", None) or "").strip()
                if nm_id_key:
                    advert_bucket_id_by_nm_id[nm_id_key] = bucket_id

            if bucket_id not in buckets:
                buckets[bucket_id] = LeakBucket(
                    id=bucket_id,
                    name=bucket_name,
                    revenue=Decimal("0"),
                    gross_profit=Decimal("0"),
                    returns=Decimal("0"),
                    logistics=Decimal("0"),
                    ad_spend=Decimal("0"),
                    trend=defaultdict(lambda: Decimal("0")),
                )

            bucket = buckets[bucket_id]
            contribution = DashboardKpiFacade.build_sales_row_contribution(row)

            bucket.revenue += contribution.revenue
            bucket.gross_profit += contribution.gross_profit
            bucket.returns += contribution.return_value
            bucket.logistics += contribution.logistics
            bucket.trend[contribution.row_date] += contribution.gross_profit

        for ad_row in ad_rows:
            if dimension == "category":
                continue
            nm_id_key = str(getattr(ad_row, "nm_id", None) or "")
            bucket_id = advert_bucket_id_by_nm_id.get(nm_id_key, nm_id_key)
            spend = DashboardFormulasService.to_decimal(getattr(ad_row, "spend", None))
            if bucket_id in buckets:
                buckets[bucket_id].ad_spend += spend

        leak_items: list[DashboardTopLeaksItem] = []
        for bucket in buckets.values():
            if not cls._has_diagnostic_value(bucket):
                continue

            margin = DashboardFormulasService.ratio(bucket.gross_profit, bucket.revenue).value
            drr = DashboardFormulasService.ratio(bucket.ad_spend, bucket.revenue).value
            logistics_pct = DashboardFormulasService.ratio(bucket.logistics, bucket.revenue).value
            returns_pct = DashboardFormulasService.ratio(bucket.returns, bucket.revenue).value

            margin_status = DashboardThresholdsService.classify_desc(margin, threshold_config.margin_warn, threshold_config.margin_critical)
            drr_status = DashboardThresholdsService.classify_asc(drr, threshold_config.drr_warn, threshold_config.drr_critical)
            logistics_status = DashboardThresholdsService.classify_asc(logistics_pct, threshold_config.logistics_warn, threshold_config.logistics_critical)
            returns_status = DashboardThresholdsService.classify_asc(returns_pct, threshold_config.returns_warn, threshold_config.returns_critical)
            statuses = [margin_status, drr_status, logistics_status, returns_status]
            status = "critical" if "critical" in statuses else "warn" if "warn" in statuses else "ok"

            if margin_status == "critical":
                reason = "низкая маржа"
            elif drr_status == "critical":
                reason = "высокий DRR"
            elif logistics_status == "critical":
                reason = "рост логистики"
            elif returns_status == "critical":
                reason = "рост возвратов"
            elif margin_status == "warn":
                reason = "маржа ниже цели"
            elif drr_status == "warn":
                reason = "DRR выше цели"
            elif logistics_status == "warn":
                reason = "логистика выше цели"
            elif returns_status == "warn":
                reason = "возвраты выше цели"
            else:
                reason = "стабильный показатель"

            if status == "ok" and bucket.gross_profit >= Decimal("0"):
                continue

            trend_values: list[str] = []
            cursor = period_from
            while cursor <= period_to:
                trend_values.append(DashboardFormulasService.to_string(bucket.trend.get(cursor, Decimal("0"))) or "0")
                cursor += timedelta(days=1)

            leak_items.append(
                DashboardTopLeaksItem(
                    id=bucket.id,
                    name=bucket.name,
                    revenue=DashboardFormulasService.to_string(bucket.revenue) or "0",
                    gross_profit=DashboardFormulasService.to_string(bucket.gross_profit) or "0",
                    margin_pct=DashboardFormulasService.to_string(margin),
                    drr_pct=DashboardFormulasService.to_string(drr),
                    logistics_pct=DashboardFormulasService.to_string(logistics_pct),
                    returns_pct=DashboardFormulasService.to_string(returns_pct),
                    trend=DashboardTrend(bucket="day", values=trend_values),
                    status=status,
                    reason=reason,
                )
            )

        reverse = sort_direction == "desc"
        leak_items.sort(key=lambda item: Decimal(getattr(item, sort_field) or "0"), reverse=reverse)
        total = len(leak_items)
        paged_items = leak_items[offset:offset + limit]

        return DashboardTopLeaksResponse(
            dimension=dimension,
            total=total,
            not_enough_data=total < 5,
            items=paged_items,
        )
