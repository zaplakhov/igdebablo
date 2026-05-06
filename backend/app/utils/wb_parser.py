"""
Утилиты для парсинга и нормализации данных Wildberries
"""
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional


def calculate_marketplace_commission(
    gross_amount: Decimal,
    for_pay_amount: Decimal,
    acquiring_fee: Decimal,
    fallback_commission: Decimal = Decimal(0),
) -> Decimal:
    """
    Рассчитать полную комиссию маркетплейса WB.

    В финансовом отчете `ppvz_sales_commission` не покрывает всю ставку кВВ.
    Для структуры расходов нужна полная комиссия: валовая сумма товара минус
    сумма к перечислению и эквайринг.
    """
    if gross_amount > 0 and for_pay_amount:
        commission = gross_amount - abs(for_pay_amount) - abs(acquiring_fee)
        return commission if commission > 0 else Decimal(0)
    return abs(fallback_commission)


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
    
    # Валидация: проверяем, что price × quantity соответствует retail_price_withdisc_rub (если доступно)
    # Это помогает выявить случаи, когда retail_price_withdisc_rub - это общая сумма, а не цена за единицу
    import logging
    logger = logging.getLogger(__name__)
    retail_price_withdisc_rub = sale.get("retail_price_withdisc_rub") or sale.get("retailPriceWithdiscRub") or sale.get("retail_amount") or sale.get("retailAmount")
    if retail_price_withdisc_rub and price > 0 and quantity > 0:
        try:
            retail_total = Decimal(str(retail_price_withdisc_rub))
            calculated_total = price * quantity
            # Если разница больше 1% или больше 10 рублей, логируем предупреждение
            if abs(retail_total - calculated_total) > max(retail_total * Decimal("0.01"), Decimal("10")):
                logger.warning(
                    f"[wb_parser] Возможное несоответствие цен: "
                    f"price={price}, quantity={quantity}, price×quantity={calculated_total}, "
                    f"retail_price_withdisc_rub={retail_total}, разница={abs(retail_total - calculated_total)}, "
                    f"srid={sale.get('odid') or sale.get('rrd_id') or sale.get('srid', 'N/A')}"
                )
        except (ValueError, TypeError) as e:
            # Игнорируем ошибки преобразования
            pass
    
    # Пытаемся получить финансовые данные
    fallback_commission = Decimal(str(
        sale.get("commissionAmount", 0) or
        sale.get("ppvz_sales_commission", 0) or
        sale.get("ppvzSalesCommission", 0) or
        0
    ))
    logistics = Decimal(str(sale.get("logistics", 0) or sale.get("deliveryRub", 0) or 0))
    
    # Дополнительные расходы из финансового отчёта WB
    # Хранение на складе WB
    storage_fee = Decimal(str(sale.get("storageFee", 0) or sale.get("storage_fee", 0) or sale.get("paid_storage", 0) or 0))
    # Штрафы
    penalty = Decimal(str(sale.get("penalty", 0) or 0))
    # Эквайринг (платежная комиссия)
    acquiring_fee = Decimal(str(sale.get("acquiringFee", 0) or sale.get("acquiring_fee", 0) or sale.get("payment_processing", 0) or 0))
    # Реклама (промо-акции, доп. услуги)
    advertising = Decimal(str(sale.get("supplierPromo", 0) or sale.get("supplier_promo", 0) or sale.get("advertising", 0) or 0))
    # Компенсация скидки по программе лояльности (появилось 20 сентября 2025)
    cashback_commission_change = Decimal(str(
        sale.get("cashbackCommissionChange", 0) or
        sale.get("cashback_commission_change", 0) or
        sale.get("additional_payment", 0) or
        0
    ))

    # Новые поля для классификации
    payment_reason = (
        sale.get("paymentReason") or
        sale.get("payment_reason") or
        sale.get("Обоснование для оплаты") or
        sale.get("supplier_oper_name") or
        ""
    )
    document_type = (
        sale.get("documentType") or
        sale.get("document_type") or
        sale.get("Тип документа") or
        sale.get("doc_type_name") or
        ""
    )
    return_quantity = int(
        sale.get("returnQuantity", 0) or
        sale.get("return_quantity", 0) or
        sale.get("Количество возврата", 0) or
        0
    )
    srid = (
        sale.get("srid") or
        sale.get("sRid") or
        sale.get("Srid") or
        sale.get("odid") or
        sale.get("rrd_id") or
        ""
    )
    supply_number = str(
        sale.get("supplyNumber", "") or
        sale.get("supply_number", "") or
        sale.get("Номер поставки", "") or
        ""
    )
    for_pay_amount = Decimal(str(
        sale.get("forPay", 0) or
        sale.get("ppvz_for_pay", 0) or
        sale.get("ppvzForPay", 0) or
        sale.get("for_pay", 0) or
        sale.get("К перечислению Продавцу за реализованный Товар", 0) or
        0
    ))
    commission = calculate_marketplace_commission(
        price * abs(quantity or 1),
        for_pay_amount,
        acquiring_fee,
        fallback_commission,
    )
    expense_types = (
        sale.get("expenseTypes") or
        sale.get("expense_types") or
        sale.get("Виды логистики, штрафов и корректировок ВВ") or
        ""
    )
    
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
    
    # Определение текущего эвристического сегмента исполнения (FBO/FBS).
    # Это не полная модель работы WB, а ограниченный fulfillment-срез
    # для аналитики продаж на основе доступных полей отчета.
    sale_type = sale.get("saleType") or sale.get("sale_type")
    warehouse_name = sale.get("warehouseName") or sale.get("warehouse_name")
    warehouse_type = sale.get("warehouseType") or sale.get("warehouse_type")
    delivery_type_raw = sale.get("deliveryType") or sale.get("delivery_type") or sale.get("delivery_method")

    def _normalize_delivery_type(raw_value, sale_type_value, warehouse_name_value, warehouse_type_value) -> str:
        if isinstance(raw_value, str):
            raw_upper = raw_value.strip().upper()
            if raw_upper in {"FBO", "FBW", "WB", "СКЛАД WB"}:
                return "FBO"
            if raw_upper in {"FBS", "MARKETPLACE"}:
                return "FBS"

        if isinstance(sale_type_value, bool):
            return "FBO" if sale_type_value else "FBS"

        if sale_type_value is not None:
            sale_type_str = str(sale_type_value).strip().upper()
            if sale_type_str in {"1", "FBO", "FBW", "WB"}:
                return "FBO"
            if sale_type_str in {"0", "FBS", "MARKETPLACE"}:
                return "FBS"

        if warehouse_type_value:
            wh_type = str(warehouse_type_value).strip().upper()
            if wh_type in {"FBO", "FBW", "WB"}:
                return "FBO"
            if wh_type in {"FBS", "MARKETPLACE"}:
                return "FBS"

        if warehouse_name_value:
            return "FBO"

        return "FBS"
    
    # Приоритет: warehouse_name - самый надежный признак.
    # Если есть warehouse_name, считаем это сегментом склада WB.
    delivery_type = _normalize_delivery_type(
        delivery_type_raw,
        sale_type,
        warehouse_name,
        warehouse_type,
    )
    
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
        "cashback_commission_change": cashback_commission_change,
        "cost_price": cost_price,
        "profit": profit,
        "roi": roi,
        "margin": margin,
        "category": sale.get("category", ""),
        "brand": sale.get("brand", ""),
        "delivery_type": delivery_type,
        "payment_reason": payment_reason,
        "document_type": document_type,
        "return_quantity": return_quantity,
        "srid": srid,
        "supply_number": supply_number,
        "for_pay_amount": for_pay_amount,
        "expense_types": expense_types,
    }


def normalize_order_data(order: Dict) -> Dict:
    """Нормализация данных о заказе из WB API"""
    return {
        "date": parse_sale_date(order.get("date", "")),
        "last_change_date": parse_sale_date(order.get("lastChangeDate", "")) if order.get("lastChangeDate") else None,
        "nm_id": str(order.get("nmId", "")),
        "sku": order.get("supplierArticle", ""),
        "warehouse_name": order.get("warehouseName", ""),
        "warehouse_type": order.get("warehouseType", ""),
        "total_price": Decimal(str(order.get("totalPrice", 0))),
        "discount_percent": int(order.get("discountPercent", 0)),
        "price_with_disc": Decimal(str(order.get("priceWithDisc", 0))),
        "finished_price": Decimal(str(order.get("finishedPrice", 0))),
        "is_cancel": order.get("isCancel", False),
        "cancel_date": parse_sale_date(order.get("cancelDate", "")) if order.get("cancelDate") and order.get("cancelDate") != "0001-01-01T00:00:00" else None,
        "order_id": str(order.get("gNumber", "")),
        "srid": order.get("srid", ""),
        "category": order.get("category", ""),
        "subject": order.get("subject", ""),
        "brand": order.get("brand", ""),
        "region_name": order.get("regionName", ""),
    }



def classify_operation(sales_data: Dict) -> str:
    """
    Классификация типа операции на основе полей из WB API
    
    Типы операций:
    - sale: Продажа
    - return: Возврат
    - logistics_delivery: Логистика (доставка)
    - logistics_return: Логистика (возврат товара покупателем)
    - reimbursement: Возмещение издержек (корректировка комиссии)
    - pvz_reimbursement: Возмещение за ПВЗ
    - storage: Хранение
    - logistics_correction: Коррекция логистики
    - withholding: Удержание
    - penalty: Штрафы
    - acquiring_correction: Корректировка эквайринга
    - storage_recalc: Пересчет хранения
    - acceptance_recalc: Пересчет платной приемки
    - logistics_reversal: Сторно логистики
    - acceptance: Платная приемка
    - damage_compensation: Компенсация ущерба
    - loyalty_discount_compensation: Компенсация скидки по программе лояльности
    - sales_correction: Коррекция продаж
    - voluntary_return_compensation: Добровольная компенсация при возврате
    - payment_schedule_change: Изменение срока перечисления
    - sale_inferred: Продажа, восстановленная по денежным признакам
    - unclassified_money_flow: Денежная строка без надежной классификации
    - other: Другое (только нулевые/технические строки)
    
    Args:
        sales_data: Нормализованные данные о продаже
        
    Returns:
        Строковый код типа операции
    """
    payment_reason = sales_data.get("payment_reason", "")
    document_type = sales_data.get("document_type", "")
    quantity = sales_data.get("quantity", 0)
    price = sales_data.get("price", 0)
    return_quantity = sales_data.get("return_quantity", 0)
    expense_types = sales_data.get("expense_types", "")
    nm_id = str(sales_data.get("nm_id", "") or "")
    sku = str(sales_data.get("sku", "") or "")
    for_pay_amount = Decimal(str(sales_data.get("for_pay_amount", 0) or 0))
    commission = Decimal(str(sales_data.get("commission", 0) or 0))
    logistics = Decimal(str(sales_data.get("logistics", 0) or 0))
    storage_fee = Decimal(str(sales_data.get("storage_fee", 0) or 0))
    penalty = Decimal(str(sales_data.get("penalty", 0) or 0))
    acquiring_fee = Decimal(str(sales_data.get("acquiring_fee", 0) or 0))
    deduction = Decimal(str(sales_data.get("deduction", 0) or 0))
    additional_payment = Decimal(str(sales_data.get("additional_payment", 0) or 0))
    
    # Логика классификации на основе анализа выгрузки WB
    if payment_reason == "Продажа" and document_type == "Продажа":
        return "sale"
    elif payment_reason == "Возврат" and document_type == "Возврат":
        return "return"
    elif payment_reason == "Логистика":
        if return_quantity > 0:
            return "logistics_return"
        else:
            return "logistics_delivery"
    elif "Возмещение издержек" in payment_reason:
        return "reimbursement"
    elif "Возмещение за выдачу" in payment_reason:
        return "pvz_reimbursement"
    elif payment_reason == "Хранение":
        return "storage"
    elif payment_reason == "Коррекция логистики":
        return "logistics_correction"
    elif payment_reason == "Удержание":
        return "withholding"
    elif payment_reason == "Штраф":
        return "penalty"
    elif payment_reason == "Корректировка эквайринга":
        return "acquiring_correction"
    elif "Пересчет хранения" in payment_reason:
        return "storage_recalc"
    elif "Пересчет платной приемки" in payment_reason:
        return "acceptance_recalc"
    elif "Сторно логистики" in payment_reason:
        return "logistics_reversal"
    elif payment_reason == "Платная приемка":
        return "acceptance"
    elif payment_reason == "Компенсация ущерба":
        return "damage_compensation"
    elif payment_reason == "Компенсация скидки по программе лояльности":
        return "loyalty_discount_compensation"
    elif payment_reason == "Коррекция продаж":
        return "sales_correction"
    elif payment_reason == "Добровольная компенсация при возврате":
        return "voluntary_return_compensation"
    elif payment_reason == "Разовое изменение срока перечисления денежных средств":
        return "payment_schedule_change"
    elif not payment_reason and not document_type and nm_id and sku and quantity > 0 and Decimal(str(price or 0)) > 0 and for_pay_amount > 0:
        return "sale_inferred"
    elif any(value != 0 for value in (Decimal(str(price or 0)), for_pay_amount, commission, logistics, storage_fee, penalty, acquiring_fee, deduction, additional_payment)):
        return "unclassified_money_flow"
    else:
        return "other"
