"""
Маппер данных Wildberries (Anti-Corruption Layer)

Этот модуль обеспечивает трансформацию данных из формата Wildberries API
в доменную модель приложения, изолируя домен от внешних изменений.

Ключевые принципы:
1. Все изменения во внешнем контракте WB API должны быть отражены только здесь
2. Доменная модель не зависит от структуры ответов WB API
3. Классификация операций остается консистентной с docs/WB_CLASSIFICATION.md
"""
import logging
from datetime import datetime
from decimal import Decimal
from typing import Dict, Optional

from app.integrations.wildberries.types import WBSalesOperation, WBDomainOperation
from app.integrations.wildberries.exceptions import WBDataMappingError
from app.integrations.wildberries.operation_mapper import WBOperationMapper
from app.integrations.wildberries.data_mapper import WBDataMapperUtils
from app.utils.wb_parser import calculate_marketplace_commission

logger = logging.getLogger(__name__)


class WBDataMapper:
    """
    Маппер данных из Wildberries API в доменную модель

    Этот класс обеспечивает трансформацию сырых данных из WB API
    в доменную модель приложения.
    """

    @staticmethod
    def map_sales_operation(raw_data: Dict) -> WBSalesOperation:
        """
        Маппинг сырых данных продаж из WB API в структурированный формат

        Args:
            raw_data: Сырые данные из WB Finance API sales-reports/detailed

        Returns:
            WBSalesOperation - структурированные данные операции

        Raises:
            WBDataMappingError: Если отсутствуют обязательные поля
        """
        try:
            # Извлекаем поля с поддержкой разных вариантов именования
            nm_id = str(
                raw_data.get("nm_id") or
                raw_data.get("nmId") or
                ""
            )

            supplier_article = (
                raw_data.get("sa_name") or
                raw_data.get("saName") or
                raw_data.get("supplier_article") or
                raw_data.get("supplierArticle") or
                ""
            )

            odid = str(
                raw_data.get("odid") or
                raw_data.get("rrd_id") or
                raw_data.get("srid") or
                ""
            )

            # Дата продажи
            sale_dt_str = (
                raw_data.get("rr_dt") or
                raw_data.get("date_from") or
                raw_data.get("dateFrom") or
                raw_data.get("sale_dt") or
                raw_data.get("saleDt") or
                ""
            )
            sale_dt = WBDataMapperUtils.parse_date(sale_dt_str) if sale_dt_str else datetime.utcnow()

            # Количество
            quantity = int(raw_data.get("quantity", 1) or 1)
            if quantity == 0:
                quantity = 1

            # Цены
            retail_price = WBDataMapperUtils.safe_decimal(
                raw_data.get("retail_price_withdisc_rub") or
                raw_data.get("retailPriceWithdiscRub")
            )
            if retail_price == Decimal("0") and quantity > 0:
                retail_price = WBDataMapperUtils.safe_decimal(
                    raw_data.get("retail_amount") or
                    raw_data.get("retailAmount")
                ) / quantity

            for_pay_amount = WBDataMapperUtils.safe_decimal(
                raw_data.get("ppvz_for_pay") or
                raw_data.get("ppvzForPay") or
                raw_data.get("for_pay") or
                raw_data.get("forPay")
            )

            # Расходы
            fallback_commission = WBDataMapperUtils.safe_decimal(
                raw_data.get("ppvz_sales_commission") or
                raw_data.get("ppvzSalesCommission") or
                raw_data.get("commissionAmount") or
                raw_data.get("commission")
            )

            # Логистика = доставка + приемка
            delivery_rub = WBDataMapperUtils.safe_decimal(
                raw_data.get("delivery_rub") or
                raw_data.get("deliveryRub")
            )
            acceptance = WBDataMapperUtils.safe_decimal(
                raw_data.get("acceptance") or
                raw_data.get("paid_acceptance")
            )
            logistics = delivery_rub + acceptance

            # Дополнительные расходы
            storage_fee = WBDataMapperUtils.safe_decimal(
                raw_data.get("storage_fee") or
                raw_data.get("storageFee") or
                raw_data.get("paid_storage")
            )

            penalty = WBDataMapperUtils.safe_decimal(
                raw_data.get("penalty")
            )

            acquiring_fee = WBDataMapperUtils.safe_decimal(
                raw_data.get("acquiring_fee") or
                raw_data.get("acquiringFee") or
                raw_data.get("payment_processing")
            )
            commission = calculate_marketplace_commission(
                retail_price * abs(Decimal(str(quantity))),
                for_pay_amount,
                acquiring_fee,
                fallback_commission,
            )

            supplier_promo = WBDataMapperUtils.safe_decimal(
                raw_data.get("supplier_promo") or
                raw_data.get("supplierPromo") or
                raw_data.get("advertising")
            )

            cashback_commission_change = WBDataMapperUtils.safe_decimal(
                raw_data.get("cashback_commission_change") or
                raw_data.get("cashbackCommissionChange") or
                raw_data.get("additional_payment")
            )

            # Поля классификации
            payment_reason = (
                raw_data.get("paymentReason") or
                raw_data.get("payment_reason") or
                raw_data.get("supplier_oper_name") or
                ""
            )

            document_type = (
                raw_data.get("documentType") or
                raw_data.get("document_type") or
                raw_data.get("doc_type_name") or
                ""
            )

            return_quantity = int(
                raw_data.get("returnQuantity") or
                raw_data.get("return_quantity") or
                raw_data.get("Количество возврата") or
                0
            )

            # Метаданные
            category = (
                raw_data.get("subject_name") or
                raw_data.get("subjectName") or
                raw_data.get("category") or
                ""
            )

            brand = (
                raw_data.get("brand_name") or
                raw_data.get("brandName") or
                raw_data.get("brand") or
                ""
            )

            sale_type = raw_data.get("saleType") or raw_data.get("sale_type")
            warehouse_name = (
                raw_data.get("warehouse_name") or
                raw_data.get("warehouseName")
            )
            supply_number = str(
                raw_data.get("supplyNumber") or
                raw_data.get("supply_number") or
                ""
            )

            expense_types = (
                raw_data.get("expenseTypes") or
                raw_data.get("expense_types") or
                raw_data.get("Виды логистики, штрафов и корректировок ВВ") or
                ""
            )

            return WBSalesOperation(
                nm_id=nm_id,
                supplier_article=supplier_article,
                odid=odid,
                sale_dt=sale_dt,
                quantity=quantity,
                retail_price=retail_price,
                for_pay_amount=for_pay_amount,
                commission=commission,
                delivery_rub=logistics,
                storage_fee=storage_fee,
                penalty=penalty,
                acquiring_fee=acquiring_fee,
                supplier_promo=supplier_promo,
                cashback_commission_change=cashback_commission_change,
                payment_reason=payment_reason,
                document_type=document_type,
                return_quantity=return_quantity,
                category=category,
                brand=brand,
                sale_type=sale_type,
                warehouse_name=warehouse_name,
                supply_number=supply_number,
                raw_data=raw_data,
            )
        except Exception as e:
            raise WBDataMappingError(
                f"Ошибка при маппинге данных операции: {str(e)}",
                raw_data=raw_data
            )

    @staticmethod
    def to_domain(
        sales_operation: WBSalesOperation,
        cost_price: Optional[Decimal] = None
    ) -> WBDomainOperation:
        """
        Преобразование WBSalesOperation в доменную модель WBDomainOperation

        Args:
            sales_operation: Структурированные данные операции
            cost_price: Себестоимость товара (опционально)

        Returns:
            WBDomainOperation - доменная модель
        """
        # Определение типа доставки (FBO/FBS)
        if sales_operation.warehouse_name:
            delivery_type = "FBO"
        elif sales_operation.sale_type is not None:
            delivery_type = "FBO" if sales_operation.sale_type == 1 else "FBS"
        else:
            delivery_type = "FBS"

        # Классификация операции (используем существующую логику)
        classification_data = {
            "payment_reason": sales_operation.payment_reason,
            "document_type": sales_operation.document_type,
            "quantity": sales_operation.quantity,
            "price": sales_operation.retail_price,
            "return_quantity": sales_operation.return_quantity,
            "expense_types": "",
        }
        operation_type = classify_operation(classification_data)

        # Расчет финансов (если есть себестоимость)
        profit = None
        roi = None
        margin = None

        if cost_price:
            total_cost = cost_price * sales_operation.quantity
            total_expenses = (
                sales_operation.commission +
                sales_operation.delivery_rub +
                sales_operation.storage_fee +
                abs(sales_operation.penalty) +
                sales_operation.acquiring_fee +
                sales_operation.supplier_promo +
                sales_operation.cashback_commission_change
            )
            profit = (sales_operation.retail_price * sales_operation.quantity) - total_cost - total_expenses

            if total_cost > 0:
                roi = (profit / total_cost) * 100

            if sales_operation.retail_price > 0:
                margin = (profit / (sales_operation.retail_price * sales_operation.quantity)) * 100

        return WBDomainOperation(
            # Идентификаторы
            nm_id=sales_operation.nm_id,
            sku=sales_operation.supplier_article,
            srid=sales_operation.odid,

            # Дата и количество
            sale_dt=sales_operation.sale_dt,
            quantity=sales_operation.quantity,

            # Цены
            price=sales_operation.retail_price,
            for_pay_amount=sales_operation.for_pay_amount,

            # Расходы
            commission=sales_operation.commission,
            logistics=sales_operation.delivery_rub,
            storage_fee=sales_operation.storage_fee,
            penalty=sales_operation.penalty,
            acquiring_fee=sales_operation.acquiring_fee,
            advertising=sales_operation.supplier_promo,
            cashback_commission_change=sales_operation.cashback_commission_change,

            # Классификация
            operation_type=operation_type,
            payment_reason=sales_operation.payment_reason,
            document_type=sales_operation.document_type,
            return_quantity=sales_operation.return_quantity,
            expense_types="",

            # Метаданные
            category=sales_operation.category,
            brand=sales_operation.brand,
            delivery_type=delivery_type,
            sale_type=sales_operation.sale_type,
            warehouse_name=sales_operation.warehouse_name,
            supply_number=sales_operation.supply_number,

            # Расширенные данные
            cost_price=cost_price,
            profit=profit,
            roi=roi,
            margin=margin,
        )
