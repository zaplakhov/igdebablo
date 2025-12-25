"""
Pydantic схемы для себестоимости
"""
from pydantic import BaseModel
from typing import List


class CostPriceCreate(BaseModel):
    """Схема для создания/обновления себестоимости"""
    sku: str
    cost_price: float


class CostPriceBulkCreate(BaseModel):
    """Схема для массовой загрузки себестоимости"""
    items: List[CostPriceCreate]


class CostPriceResponse(BaseModel):
    """Схема ответа с данными себестоимости"""
    id: int
    sku: str
    cost_price: float
    updated_at: str

    class Config:
        from_attributes = True

