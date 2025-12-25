"""
Утилиты для парсинга и нормализации данных Wildberries
"""
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional


def parse_sale_date(date_str: str) -> datetime:
    """
    Парсинг даты продажи из формата WB
    
    Args:
        date_str: Дата в формате WB (например, "2024-01-15T10:30:00")
        
    Returns:
        Объект datetime
    """
    try:
        # WB API возвращает дату в формате ISO
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except Exception:
        # Fallback на другой формат если нужно
        return datetime.strptime(date_str, "%Y-%m-%d")


def normalize_sales_data(sale: Dict, cost_price: Optional[Decimal] = None) -> Dict:
    """
    Нормализация данных о продаже из WB API
    
    Args:
        sale: Сырые данные о продаже из WB API
        cost_price: Себестоимость товара (если известна)
        
    Returns:
        Нормализованные данные
    """
    # Извлечение данных из ответа WB API
    price = Decimal(str(sale.get("priceWithDisc", 0) or sale.get("finishedPrice", 0) or 0))
    quantity = int(sale.get("quantity", 1))
    
    # Пытаемся получить финансовые данные
    commission = Decimal(str(sale.get("commissionAmount", 0)))
    logistics = Decimal(str(sale.get("deliveryRub", 0)))
    
    # Дополнительные расходы из reportDetailByPeriod
    # Хранение на складе WB
    storage_fee = Decimal(str(sale.get("storageFee", 0) or sale.get("storage_fee", 0) or sale.get("paid_storage", 0) or 0))
    # Штрафы
    penalty = Decimal(str(sale.get("penalty", 0) or 0))
    # Эквайринг (платежная комиссия)
    acquiring_fee = Decimal(str(sale.get("acquiringFee", 0) or sale.get("acquiring_fee", 0) or sale.get("payment_processing", 0) or 0))
    # Реклама (промо-акции, доп. услуги)
    advertising = Decimal(str(sale.get("supplierPromo", 0) or sale.get("supplier_promo", 0) or sale.get("advertising", 0) or 0))
    
    # Если финансовых данных нет, пытаемся рассчитать из доступных полей
    # В /api/v1/supplier/sales есть поля: forPay, paymentSaleAmount, finishedPrice, priceWithDisc
    if commission == 0 and logistics == 0:
        price_with_disc = Decimal(str(sale.get("priceWithDisc", 0) or sale.get("finishedPrice", 0) or 0))
        for_pay = Decimal(str(sale.get("forPay", 0) or sale.get("paymentSaleAmount", 0) or 0))
        
        # Комиссия = цена продажи - сумма к выплате
        if price_with_disc > 0 and for_pay > 0:
            calculated_commission = price_with_disc - for_pay
            if calculated_commission > 0:
                commission = calculated_commission
                # Логистика обычно не видна в /api/v1/supplier/sales, оставляем 0
    
    # delivery_rub - отдельное поле для совместимости, но оно дублирует logistics
    # В расчете расходов используем только logistics, чтобы избежать двойного подсчета
    delivery_rub = Decimal(str(sale.get("deliveryRub", 0)))
    
    # Если logistics включает storage_fee и penalty (из старого кода wb_client),
    # то вычитаем их для получения чистой логистики
    # Но обычно в новом коде они приходят отдельно
    
    # Расчет прибыли и ROI если известна себестоимость
    profit = None
    roi = None
    margin = None
    
    if cost_price:
        total_cost = cost_price * quantity
        # Прибыль = выручка - себестоимость - все расходы
        total_expenses = commission + logistics + storage_fee + abs(penalty) + acquiring_fee + advertising
        profit = (price * quantity) - total_cost - total_expenses
        if total_cost > 0:
            roi = (profit / total_cost) * 100
        if price > 0:
            margin = (profit / (price * quantity)) * 100
    
    # Определение типа доставки (FBO/FBS)
    # FBO - товар на складе WB (есть warehouse_name) - продажа со склада WB
    # FBS - товар на складе продавца (нет warehouse_name) - продажа со склада продавца
    sale_type = sale.get("saleType") or sale.get("sale_type")
    warehouse_name = sale.get("warehouseName") or sale.get("warehouse_name")
    warehouse_type = sale.get("warehouseType") or sale.get("warehouse_type")
    
    # Приоритет: warehouse_name - самый надежный признак
    # Если есть warehouse_name, это точно FBO (товар на складе WB)
    if warehouse_name:
        delivery_type = "FBO"
    elif sale_type is not None:
        # Если нет warehouse_name, но есть saleType
        # saleType = 1 означает FBO, saleType = 0 означает FBS
        delivery_type = "FBO" if sale_type == 1 else "FBS"
    else:
        # По умолчанию считаем FBS, если нет других признаков
        # (если нет warehouse_name, значит товар на складе продавца)
        delivery_type = "FBS"
    
    return {
        "nm_id": str(sale.get("nmId", "")),
        "sku": sale.get("supplierArticle", ""),
        "sale_dt": parse_sale_date(sale.get("date", "")).date(),
        "price": price,
        "quantity": quantity,
        "commission": commission,
        "logistics": logistics,
        "delivery_rub": delivery_rub,
        "storage_fee": storage_fee,
        "penalty": penalty,
        "acquiring_fee": acquiring_fee,
        "advertising": advertising,
        "cost_price": cost_price,
        "profit": profit,
        "roi": roi,
        "margin": margin,
        "category": sale.get("category", ""),
        "brand": sale.get("brand", ""),
        "delivery_type": delivery_type,
    }


def calculate_unit_economics(sales_data: List[Dict]) -> Dict:
    """
    Расчет unit economics по списку продаж
    
    Args:
        sales_data: Список нормализованных данных о продажах
        
    Returns:
        Словарь с агрегированными показателями
    """
    total_sales = Decimal(0)
    total_revenue = Decimal(0)
    total_cost = Decimal(0)
    total_profit = Decimal(0)
    total_expenses = Decimal(0)
    
    for sale in sales_data:
        price = sale.get("price", Decimal(0))
        quantity = sale.get("quantity", 1)
        cost_price = sale.get("cost_price") or Decimal(0)
        commission = sale.get("commission", Decimal(0))
        logistics = sale.get("logistics", Decimal(0))
        storage_fee = sale.get("storage_fee", Decimal(0))
        penalty = sale.get("penalty", Decimal(0))
        acquiring_fee = sale.get("acquiring_fee", Decimal(0))
        advertising = sale.get("advertising", Decimal(0))
        
        total_sales += price * quantity
        total_revenue += price * quantity
        total_cost += cost_price * quantity
        # Учитываем все расходы
        total_expenses += commission + logistics + storage_fee + abs(penalty) + acquiring_fee + advertising
        total_profit += sale.get("profit") or Decimal(0)
    
    avg_roi = None
    avg_margin = None
    
    if total_cost > 0:
        avg_roi = (total_profit / total_cost) * 100
    
    if total_revenue > 0:
        avg_margin = (total_profit / total_revenue) * 100
    
    return {
        "total_sales": total_sales,
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "total_expenses": total_expenses,
        "total_profit": total_profit,
        "avg_roi": avg_roi or Decimal(0),
        "avg_margin": avg_margin or Decimal(0),
        "items_count": len(sales_data),
    }
