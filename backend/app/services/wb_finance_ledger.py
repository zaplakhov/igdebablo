"""
Нормализация и аудит финансового ledger Wildberries Finance API.

Источник PnL: POST /api/finance/v1/sales-reports/detailed.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, Iterable, Mapping, Optional

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.utils.wb_parser import calculate_marketplace_commission


FINANCE_SOURCE_API = "finance_v1_sales_reports_detailed"
ZERO = Decimal("0")
ONE = Decimal("1")
MONEY_FIELDS = (
    "retailPriceWithDisc",
    "retailAmount",
    "forPay",
    "ppvzSalesCommission",
    "acquiringFee",
    "deliveryService",
    "paidStorage",
    "deduction",
    "paidAcceptance",
    "penalty",
    "additionalPayment",
    "cashbackCommissionChange",
)


@dataclass(frozen=True)
class FinanceClassification:
    operation_type: str
    confidence: Decimal
    reason: str
    is_pnl_included: bool
    needs_review: bool


@dataclass(frozen=True)
class FinanceReconciliationTotals:
    retail_amount_sum: Decimal = ZERO
    for_pay_sum: Decimal = ZERO
    delivery_service_sum: Decimal = ZERO
    paid_storage_sum: Decimal = ZERO
    paid_acceptance_sum: Decimal = ZERO
    deduction_sum: Decimal = ZERO
    penalty_sum: Decimal = ZERO
    additional_payment_sum: Decimal = ZERO


@dataclass(frozen=True)
class FinanceReconciliationResult:
    status: str
    mismatches: Dict[str, Decimal]


def to_decimal(value: Any) -> Decimal:
    if value is None or value == "":
        return ZERO
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value).replace(",", "."))
    except (InvalidOperation, ValueError):
        return ZERO


def parse_finance_date(value: Any) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    raw = str(value or "").strip()
    if not raw:
        return datetime.utcnow().date()
    try:
        if "T" in raw:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
        return datetime.strptime(raw[:10], "%Y-%m-%d").date()
    except ValueError:
        return datetime.utcnow().date()


def _text(row: Mapping[str, Any], *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip() != "":
            return str(value).strip()
    return ""


def _money_present(row: Mapping[str, Any]) -> bool:
    return any(to_decimal(row.get(field)) != ZERO for field in MONEY_FIELDS)


def _is_sale_like(row: Mapping[str, Any]) -> bool:
    nm_id = _text(row, "nmId", "nm_id")
    sku = _text(row, "vendorCode", "saName", "supplierArticle", "sku")
    quantity = int(to_decimal(row.get("quantity")) or ZERO)
    price = to_decimal(row.get("retailPriceWithDisc") or row.get("retail_price_withdisc_rub"))
    for_pay = to_decimal(row.get("forPay") or row.get("ppvz_for_pay"))
    return bool(nm_id and sku and quantity > 0 and price > ZERO and for_pay > ZERO)


def classify_finance_operation(row: Mapping[str, Any]) -> FinanceClassification:
    seller_oper = _text(row, "sellerOperName", "supplier_oper_name", "payment_reason")
    doc_type = _text(row, "docTypeName", "doc_type_name", "document_type")

    if seller_oper == "Продажа" and doc_type == "Продажа":
        return FinanceClassification("sale", Decimal("1.00"), "wb_exact_sale", True, False)
    if seller_oper == "Возврат" and doc_type == "Возврат":
        return FinanceClassification("return", Decimal("1.00"), "wb_exact_return", True, False)
    if seller_oper == "Логистика":
        return FinanceClassification("logistics_delivery", Decimal("1.00"), "wb_logistics", True, False)
    if "Возмещение издержек" in seller_oper:
        return FinanceClassification("reimbursement", Decimal("1.00"), "wb_reimbursement", True, False)
    if "Возмещение за выдачу" in seller_oper:
        return FinanceClassification("pvz_reimbursement", Decimal("1.00"), "wb_pvz_reimbursement", True, False)
    if seller_oper == "Хранение":
        return FinanceClassification("storage", Decimal("1.00"), "wb_storage", True, False)
    if seller_oper == "Коррекция логистики":
        return FinanceClassification("logistics_correction", Decimal("1.00"), "wb_logistics_correction", True, False)
    if seller_oper == "Удержание":
        return FinanceClassification("withholding", Decimal("1.00"), "wb_withholding", True, False)
    if seller_oper == "Штраф":
        return FinanceClassification("penalty", Decimal("1.00"), "wb_penalty", True, False)
    if seller_oper == "Корректировка эквайринга":
        return FinanceClassification("acquiring_correction", Decimal("1.00"), "wb_acquiring_correction", True, False)
    if "Пересчет хранения" in seller_oper:
        return FinanceClassification("storage_recalc", Decimal("1.00"), "wb_storage_recalc", True, False)
    if "Пересчет платной приемки" in seller_oper:
        return FinanceClassification("acceptance_recalc", Decimal("1.00"), "wb_acceptance_recalc", True, False)
    if "Сторно логистики" in seller_oper:
        return FinanceClassification("logistics_reversal", Decimal("1.00"), "wb_logistics_reversal", True, False)
    if seller_oper == "Платная приемка":
        return FinanceClassification("acceptance", Decimal("1.00"), "wb_acceptance", True, False)
    if seller_oper == "Компенсация ущерба":
        return FinanceClassification("damage_compensation", Decimal("1.00"), "wb_damage_compensation", True, False)
    if seller_oper == "Компенсация скидки по программе лояльности":
        return FinanceClassification("loyalty_discount_compensation", Decimal("1.00"), "wb_loyalty_discount_compensation", True, False)
    if seller_oper == "Коррекция продаж":
        return FinanceClassification("sales_correction", Decimal("1.00"), "wb_sales_correction", True, False)
    if seller_oper == "Добровольная компенсация при возврате":
        return FinanceClassification("voluntary_return_compensation", Decimal("1.00"), "wb_voluntary_return_compensation", True, False)
    if seller_oper == "Разовое изменение срока перечисления денежных средств":
        return FinanceClassification("payment_schedule_change", Decimal("1.00"), "wb_payment_schedule_change", True, False)

    if not seller_oper and not doc_type and _is_sale_like(row):
        return FinanceClassification("sale_inferred", Decimal("0.70"), "sale_like_blank_wb_operation", True, True)

    if _money_present(row):
        return FinanceClassification("unclassified_money_flow", Decimal("0.00"), "money_without_known_wb_operation", False, True)

    return FinanceClassification("other", Decimal("0.00"), "zero_money_technical_row", False, False)


def _delivery_type(row: Mapping[str, Any]) -> str:
    raw = _text(row, "deliveryMethod", "delivery_method", "saleType", "sale_type")
    raw_upper = raw.upper()
    if "FBO" in raw_upper or "FBW" in raw_upper or raw_upper == "WB":
        return "FBO"
    if "FBS" in raw_upper or "MARKETPLACE" in raw_upper:
        return "FBS"
    office_name = _text(row, "officeName", "warehouseName", "warehouse_name")
    return "FBO" if office_name else "FBS"


def normalize_finance_report_row(row: Mapping[str, Any], cost_price: Optional[Decimal] = None) -> Dict[str, Any]:
    quantity = int(to_decimal(row.get("quantity")) or ZERO)
    abs_quantity = abs(quantity) or 1
    price = to_decimal(row.get("retailPriceWithDisc") or row.get("retail_price_withdisc_rub"))
    retail_amount = to_decimal(row.get("retailAmount") or row.get("retail_amount"))
    if price == ZERO and retail_amount != ZERO and abs_quantity:
        price = retail_amount / Decimal(abs_quantity)
    gross_amount = price * Decimal(abs_quantity)
    for_pay = to_decimal(row.get("forPay") or row.get("ppvz_for_pay"))
    acquiring_fee = to_decimal(row.get("acquiringFee") or row.get("acquiring_fee"))
    fallback_commission = to_decimal(row.get("ppvzSalesCommission") or row.get("ppvz_sales_commission"))
    commission = calculate_marketplace_commission(gross_amount, for_pay, acquiring_fee, fallback_commission)
    delivery_service = to_decimal(row.get("deliveryService") or row.get("delivery_rub") or row.get("deliveryRub"))
    paid_acceptance = to_decimal(row.get("paidAcceptance") or row.get("acceptance"))
    paid_storage = to_decimal(row.get("paidStorage") or row.get("storage_fee") or row.get("storageFee"))
    deduction = to_decimal(row.get("deduction"))
    penalty = to_decimal(row.get("penalty"))
    additional_payment = to_decimal(row.get("additionalPayment") or row.get("additional_payment"))
    cashback_commission_change = to_decimal(row.get("cashbackCommissionChange") or row.get("cashback_commission_change"))
    classification = classify_finance_operation(row)

    # В Finance API фильтр dateFrom/dateTo работает по дате строки отчета (rrDate).
    # Для PnL периода расходы вроде хранения и корректировок должны попадать в отчетный период,
    # даже если исходная saleDt относится к более ранней продаже.
    sale_dt = parse_finance_date(row.get("rrDate") or row.get("rr_dt") or row.get("saleDt") or row.get("date"))
    total_cost = cost_price * abs_quantity if cost_price is not None else None
    operation_type = classification.operation_type
    is_sale = operation_type in {"sale", "sale_inferred"}
    is_return = operation_type == "return"
    profit = None
    roi = None
    margin = None
    if total_cost is not None and (is_sale or is_return):
        sign = Decimal("-1") if is_return else Decimal("1")
        total_expenses = commission + delivery_service + paid_acceptance + paid_storage + abs(penalty) + abs(deduction) + acquiring_fee
        profit = sign * gross_amount - total_cost - total_expenses + additional_payment - cashback_commission_change
        if total_cost > ZERO:
            roi = (profit / total_cost) * Decimal("100")
        if gross_amount > ZERO:
            margin = (profit / gross_amount) * Decimal("100")

    return {
        "wb_rrd_id": _text(row, "rrdId", "rrd_id"),
        "raw_operation_name": _text(row, "sellerOperName", "supplier_oper_name"),
        "raw_doc_type": _text(row, "docTypeName", "doc_type_name"),
        "source_api": FINANCE_SOURCE_API,
        "classification_confidence": classification.confidence,
        "classification_reason": classification.reason,
        "is_pnl_included": classification.is_pnl_included,
        "needs_classification_review": classification.needs_review,
        "operation_type": operation_type,
        "nm_id": _text(row, "nmId", "nm_id"),
        "sku": _text(row, "vendorCode", "saName", "supplierArticle"),
        "sale_dt": sale_dt,
        "price": price,
        "retail_amount": retail_amount if retail_amount != ZERO else gross_amount,
        "quantity": quantity,
        "commission": commission,
        "logistics": delivery_service + paid_acceptance,
        "delivery_rub": delivery_service,
        "delivery_service": delivery_service,
        "paid_acceptance": paid_acceptance,
        "storage_fee": paid_storage,
        "deduction": deduction,
        "penalty": penalty,
        "acquiring_fee": acquiring_fee,
        "advertising": to_decimal(row.get("sellerPromo") or row.get("supplierPromo") or row.get("supplier_promo")),
        "additional_payment": additional_payment,
        "cashback_commission_change": cashback_commission_change,
        "cost_price": total_cost,
        "profit": profit,
        "roi": roi,
        "margin": margin,
        "category": _text(row, "subjectName", "subject_name", "category"),
        "brand": _text(row, "brandName", "brand_name", "brand"),
        "delivery_type": _delivery_type(row),
        "payment_reason": _text(row, "sellerOperName", "supplier_oper_name"),
        "document_type": _text(row, "docTypeName", "doc_type_name"),
        "return_quantity": int(to_decimal(row.get("returnAmount") or row.get("return_amount")) or ZERO),
        "srid": _text(row, "srid"),
        "supply_number": _text(row, "giId", "gi_id"),
        "for_pay_amount": for_pay,
        "expense_types": _text(row, "bonusTypeName", "expenseTypes", "expense_types"),
    }


def _value(row: Any, *keys: str) -> Any:
    for key in keys:
        if isinstance(row, Mapping):
            value = row.get(key)
        else:
            value = getattr(row, key, None)
        if value is not None and value != "":
            return value
    return None


def totals_from_rows(rows: Iterable[Any]) -> FinanceReconciliationTotals:
    rows_list = list(rows)
    return FinanceReconciliationTotals(
        retail_amount_sum=sum((to_decimal(_value(row, "retailAmount", "retail_amount")) for row in rows_list), ZERO),
        for_pay_sum=sum((to_decimal(_value(row, "forPay", "ppvz_for_pay", "for_pay_amount")) for row in rows_list), ZERO),
        delivery_service_sum=sum((to_decimal(_value(row, "deliveryService", "delivery_service", "delivery_rub")) for row in rows_list), ZERO),
        paid_storage_sum=sum((to_decimal(_value(row, "paidStorage", "paid_storage", "storage_fee")) for row in rows_list), ZERO),
        paid_acceptance_sum=sum((to_decimal(_value(row, "paidAcceptance", "paid_acceptance", "acceptance")) for row in rows_list), ZERO),
        deduction_sum=sum((to_decimal(_value(row, "deduction")) for row in rows_list), ZERO),
        penalty_sum=sum((to_decimal(_value(row, "penalty")) for row in rows_list), ZERO),
        additional_payment_sum=sum((to_decimal(_value(row, "additionalPayment", "additional_payment")) for row in rows_list), ZERO),
    )


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def reconcile_finance_totals(
    local: FinanceReconciliationTotals,
    wb: FinanceReconciliationTotals,
    *,
    absolute_tolerance: Decimal = Decimal("1.00"),
    relative_tolerance: Decimal = Decimal("0.001"),
) -> FinanceReconciliationResult:
    mismatches: Dict[str, Decimal] = {}
    for field_name in local.__dataclass_fields__:
        local_value = _quantize(getattr(local, field_name))
        wb_value = _quantize(getattr(wb, field_name))
        delta = local_value - wb_value
        allowed = max(absolute_tolerance, abs(wb_value) * relative_tolerance)
        if abs(delta) > allowed:
            mismatches[field_name] = delta

    return FinanceReconciliationResult(
        status="reconciliation_failed" if mismatches else "reconciled",
        mismatches=mismatches,
    )


def record_finance_reconciliation(
    db: Session,
    *,
    wb_account_id: int,
    date_from: date,
    date_to: date,
    api_rows: Iterable[Mapping[str, Any]],
    local_rows: Optional[Iterable[Any]] = None,
    absolute_tolerance: Decimal = Decimal("1.00"),
    relative_tolerance: Decimal = Decimal("0.001"),
) -> FinanceReconciliationResult:
    """Сравнивает суммы WB Finance API с сохраненными строками и пишет SyncLog."""
    from app.models.sales_data import SalesData
    from app.models.sync_log import SyncLog

    api_rows_list = list(api_rows)
    if local_rows is None:
        local_rows = (
            db.query(SalesData)
            .filter(
                SalesData.wb_account_id == wb_account_id,
                SalesData.sale_dt >= date_from,
                SalesData.sale_dt <= date_to,
                SalesData.source_api == FINANCE_SOURCE_API,
            )
            .all()
        )

    local_totals = totals_from_rows(list(local_rows))
    wb_totals = totals_from_rows(api_rows_list)
    result = reconcile_finance_totals(
        local_totals,
        wb_totals,
        absolute_tolerance=absolute_tolerance,
        relative_tolerance=relative_tolerance,
    )
    mismatch_details = {key: str(_quantize(value)) for key, value in result.mismatches.items()}

    log = SyncLog(
        wb_account_id=wb_account_id,
        endpoint="finance_reconciliation",
        date_from=date_from,
        date_to=date_to,
        status="success" if result.status == "reconciled" else "failed",
        records_fetched=len(api_rows_list),
        error_code=result.status,
        error_message=json.dumps(mismatch_details, ensure_ascii=False) if mismatch_details else None,
        completed_at=datetime.utcnow(),
    )

    try:
        db.add(log)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    return result
