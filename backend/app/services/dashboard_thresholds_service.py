"""
Пороговые правила и бизнес-интерпретация изменений dashboard v2.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from sqlalchemy.orm import Session

from app.models.kpi_thresholds import KPIThresholds


StatusName = Literal["ok", "warn", "critical"]
DeltaMeaning = Literal["improved", "worsened", "neutral"]


@dataclass
class DashboardThresholdConfig:
    margin_warn: Decimal
    margin_critical: Decimal
    drr_warn: Decimal
    drr_critical: Decimal
    returns_warn: Decimal
    returns_critical: Decimal
    logistics_warn: Decimal
    logistics_critical: Decimal


class DashboardThresholdsService:
    """Нормализация статусов и интерпретация дельт."""

    @staticmethod
    def get_config(db: Session, user_id: int) -> DashboardThresholdConfig:
        thresholds = db.query(KPIThresholds).filter(KPIThresholds.user_id == user_id).first()
        if thresholds is None:
            thresholds = KPIThresholds(user_id=user_id)
            db.add(thresholds)
            db.commit()
            db.refresh(thresholds)

        return DashboardThresholdConfig(
            margin_warn=Decimal(str(thresholds.margin_warn)),
            margin_critical=Decimal(str(thresholds.margin_critical)),
            drr_warn=Decimal(str(thresholds.drr_warn)),
            drr_critical=Decimal(str(thresholds.drr_critical)),
            returns_warn=Decimal(str(thresholds.returns_warn)),
            returns_critical=Decimal(str(thresholds.returns_critical)),
            logistics_warn=Decimal(str(thresholds.logistics_warn)),
            logistics_critical=Decimal(str(thresholds.logistics_critical)),
        )

    @staticmethod
    def classify_desc(value: Decimal | None, warn: Decimal, critical: Decimal) -> StatusName:
        if value is None:
            return "warn"
        if value <= critical:
            return "critical"
        if value <= warn:
            return "warn"
        return "ok"

    @staticmethod
    def classify_asc(value: Decimal | None, warn: Decimal, critical: Decimal) -> StatusName:
        if value is None:
            return "warn"
        if value >= critical:
            return "critical"
        if value >= warn:
            return "warn"
        return "ok"

    @staticmethod
    def delta_meaning(delta_value: Decimal | None, *, higher_is_better: bool) -> DeltaMeaning:
        if delta_value is None or delta_value == 0:
            return "neutral"
        if higher_is_better:
            return "improved" if delta_value > 0 else "worsened"
        return "improved" if delta_value < 0 else "worsened"
