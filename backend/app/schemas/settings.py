"""
Схемы настроек пользователя.
"""
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator, model_validator


class KPIThresholdsBase(BaseModel):
    margin_warn: Decimal = Field(default=Decimal("20"), ge=0, le=100)
    margin_critical: Decimal = Field(default=Decimal("10"), ge=0, le=100)
    drr_warn: Decimal = Field(default=Decimal("30"), ge=0, le=100)
    drr_critical: Decimal = Field(default=Decimal("40"), ge=0, le=100)
    returns_warn: Decimal = Field(default=Decimal("8"), ge=0, le=100)
    returns_critical: Decimal = Field(default=Decimal("12"), ge=0, le=100)
    logistics_warn: Decimal = Field(default=Decimal("20"), ge=0, le=100)
    logistics_critical: Decimal = Field(default=Decimal("28"), ge=0, le=100)

    @field_validator(
        "margin_warn",
        "margin_critical",
        "drr_warn",
        "drr_critical",
        "returns_warn",
        "returns_critical",
        "logistics_warn",
        "logistics_critical",
        mode="before",
    )
    @classmethod
    def normalize_decimal(cls, value):
        if value is None:
            return value
        return Decimal(str(value))

    @model_validator(mode="after")
    def validate_relations(self):
        if self.margin_warn <= self.margin_critical:
            raise ValueError("Для margin должно выполняться: warn > critical")
        if self.drr_warn >= self.drr_critical:
            raise ValueError("Для DRR должно выполняться: warn < critical")
        if self.returns_warn >= self.returns_critical:
            raise ValueError("Для возвратов должно выполняться: warn < critical")
        if self.logistics_warn >= self.logistics_critical:
            raise ValueError("Для логистики должно выполняться: warn < critical")
        return self


class KPIThresholdsResponse(KPIThresholdsBase):
    id: int
    user_id: int

    class Config:
        from_attributes = True


class KPIThresholdsUpdate(KPIThresholdsBase):
    pass
