"""
Общие bulk-операции для строк финансового отчета WB.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import logging
from typing import Any, Iterable, Mapping, Sequence

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.cost_price import CostPrice
from app.models.sales_data import SalesData
from app.models.wb_account import WBAccount
from app.services.wb_finance_ledger import normalize_finance_report_row


logger = logging.getLogger(__name__)

CALCULATED_METRIC_FIELDS = {"cost_price", "profit", "roi", "margin"}
DEFAULT_BULK_BATCH_SIZE = 500
SALE_OPERATION_TYPES = ("sale", "sale_inferred")


@dataclass(frozen=True)
class FinanceRowsUpsertResult:
    processed: int
    inserted: int
    updated: int
    skipped_invalid: int
    total_commission: Decimal
    total_logistics: Decimal


@dataclass(frozen=True)
class CostPriceApplyResult:
    updated_count: int
    matches_by_nm_id: int
    matches_by_sku: int
    candidates_count: int
    cost_prices_count: int


def _chunks(items: Sequence[dict[str, Any]], batch_size: int) -> Iterable[Sequence[dict[str, Any]]]:
    for index in range(0, len(items), batch_size):
        yield items[index:index + batch_size]


def _normalized_key(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _build_cost_price_map(cost_prices: Iterable[CostPrice]) -> dict[str, Decimal]:
    result: dict[str, Decimal] = {}
    for cost_price in cost_prices:
        sku = _normalized_key(cost_price.sku)
        if sku:
            result[sku] = Decimal(str(cost_price.cost_price))
    return result


def load_cost_price_map(db: Session, user_id: int) -> dict[str, Decimal]:
    cost_prices = db.query(CostPrice).filter(CostPrice.user_id == user_id).all()
    return _build_cost_price_map(cost_prices)


def _resolve_raw_row_cost_price(row: Mapping[str, Any], cost_price_map: Mapping[str, Decimal]) -> Decimal | None:
    for key in ("vendorCode", "saName", "supplierArticle", "sku", "nmId", "nm_id"):
        value = _normalized_key(row.get(key))
        if value and value in cost_price_map:
            return cost_price_map[value]
    return None


def _identity_key(normalized: Mapping[str, Any]) -> tuple[str, Any] | None:
    wb_rrd_id = _normalized_key(normalized.get("wb_rrd_id"))
    if wb_rrd_id:
        return ("rrd", wb_rrd_id)

    nm_id = _normalized_key(normalized.get("nm_id"))
    sale_dt = normalized.get("sale_dt")
    if nm_id and sale_dt:
        return ("legacy", (nm_id, sale_dt))
    return None


def _fetch_existing_sales_by_identity(
    db: Session,
    *,
    user_id: int,
    wb_account_id: int,
    normalized_rows: Sequence[Mapping[str, Any]],
) -> dict[tuple[str, Any], SalesData]:
    rrd_ids = {
        _normalized_key(row.get("wb_rrd_id"))
        for row in normalized_rows
        if _normalized_key(row.get("wb_rrd_id"))
    }
    fallback_keys = {
        (_normalized_key(row.get("nm_id")), row.get("sale_dt"))
        for row in normalized_rows
        if not _normalized_key(row.get("wb_rrd_id")) and _normalized_key(row.get("nm_id")) and row.get("sale_dt")
    }

    existing: dict[tuple[str, Any], SalesData] = {}

    if rrd_ids:
        rows = (
            db.query(SalesData)
            .filter(
                SalesData.user_id == user_id,
                SalesData.wb_account_id == wb_account_id,
                SalesData.wb_rrd_id.in_(rrd_ids),
            )
            .all()
        )
        for row in rows:
            existing[("rrd", _normalized_key(row.wb_rrd_id))] = row

    if fallback_keys:
        nm_ids = {key[0] for key in fallback_keys}
        dates = {key[1] for key in fallback_keys}
        rows = (
            db.query(SalesData)
            .filter(
                SalesData.user_id == user_id,
                SalesData.wb_account_id == wb_account_id,
                SalesData.nm_id.in_(nm_ids),
                SalesData.sale_dt.in_(dates),
            )
            .all()
        )
        for row in rows:
            key = ("legacy", (_normalized_key(row.nm_id), row.sale_dt))
            if key in fallback_keys and key not in existing:
                existing[key] = row

    return existing


def _apply_normalized_fields(existing: SalesData, normalized: Mapping[str, Any]) -> None:
    for field_name, field_value in normalized.items():
        if field_name in CALCULATED_METRIC_FIELDS and field_value is None:
            continue
        setattr(existing, field_name, field_value)


def upsert_finance_report_rows(
    db: Session,
    *,
    wb_account: WBAccount,
    rows: Sequence[Mapping[str, Any]],
    cost_price_map: Mapping[str, Decimal] | None = None,
    batch_size: int = DEFAULT_BULK_BATCH_SIZE,
) -> FinanceRowsUpsertResult:
    normalized_rows: list[dict[str, Any]] = []
    skipped_invalid = 0
    total_commission = Decimal("0")
    total_logistics = Decimal("0")

    for row in rows:
        try:
            cost_price = _resolve_raw_row_cost_price(row, cost_price_map or {})
            normalized = normalize_finance_report_row(row, cost_price)
            if not _normalized_key(normalized.get("wb_rrd_id")):
                normalized["wb_rrd_id"] = None
            normalized_rows.append(normalized)
            total_commission += Decimal(str(normalized.get("commission") or 0))
            total_logistics += Decimal(str(normalized.get("logistics") or 0))
        except Exception as error:
            skipped_invalid += 1
            logger.warning(
                "Не удалось нормализовать строку WB Finance: %s, данные=%s",
                error,
                dict(list(row.items())[:5]),
            )

    existing_by_identity = _fetch_existing_sales_by_identity(
        db,
        user_id=wb_account.user_id,
        wb_account_id=wb_account.id,
        normalized_rows=normalized_rows,
    )

    insert_rows: list[dict[str, Any]] = []
    pending_insert_indexes: dict[tuple[str, Any], int] = {}
    updated = 0

    for normalized in normalized_rows:
        key = _identity_key(normalized)
        existing = existing_by_identity.get(key) if key else None
        if existing is None:
            insert_row = {
                "user_id": wb_account.user_id,
                "wb_account_id": wb_account.id,
                **normalized,
            }
            if key and key in pending_insert_indexes:
                insert_rows[pending_insert_indexes[key]] = insert_row
                continue
            if key:
                pending_insert_indexes[key] = len(insert_rows)
            insert_rows.append(insert_row)
            continue

        _apply_normalized_fields(existing, normalized)
        updated += 1

    for batch in _chunks(insert_rows, batch_size):
        db.bulk_insert_mappings(SalesData, list(batch))

    return FinanceRowsUpsertResult(
        processed=len(normalized_rows),
        inserted=len(insert_rows),
        updated=updated,
        skipped_invalid=skipped_invalid,
        total_commission=total_commission,
        total_logistics=total_logistics,
    )


def _decimal_attr(sale: SalesData, field_name: str) -> Decimal:
    return Decimal(str(getattr(sale, field_name, None) or 0))


def _apply_row_cost_metrics(sale: SalesData, unit_cost_price: Decimal) -> None:
    quantity = abs(int(sale.quantity or 0)) or 1
    total_cost = Decimal(str(unit_cost_price)) * Decimal(quantity)
    total_revenue = _decimal_attr(sale, "price") * Decimal(quantity)
    total_expenses = (
        _decimal_attr(sale, "commission")
        + _decimal_attr(sale, "logistics")
        + _decimal_attr(sale, "storage_fee")
        + abs(_decimal_attr(sale, "penalty"))
        + abs(_decimal_attr(sale, "deduction"))
        - _decimal_attr(sale, "additional_payment")
        + _decimal_attr(sale, "acquiring_fee")
        + _decimal_attr(sale, "advertising")
    )
    profit = total_revenue - total_cost - total_expenses

    sale.cost_price = total_cost
    sale.profit = profit
    if total_cost > 0:
        sale.roi = (profit / total_cost) * Decimal("100")
    if total_revenue > 0:
        sale.margin = (profit / total_revenue) * Decimal("100")


def apply_cost_prices_to_sales_period(
    db: Session,
    *,
    user_id: int,
    wb_account_id: int,
    date_from: date,
    date_to: date,
    operation_types: Sequence[str] | None = SALE_OPERATION_TYPES,
) -> CostPriceApplyResult:
    cost_prices = db.query(CostPrice).filter(CostPrice.user_id == user_id).all()
    cost_price_map = _build_cost_price_map(cost_prices)
    if not cost_price_map:
        return CostPriceApplyResult(
            updated_count=0,
            matches_by_nm_id=0,
            matches_by_sku=0,
            candidates_count=0,
            cost_prices_count=0,
        )

    query = db.query(SalesData).filter(
        SalesData.user_id == user_id,
        SalesData.wb_account_id == wb_account_id,
        SalesData.sale_dt >= date_from,
        SalesData.sale_dt <= date_to,
        or_(SalesData.cost_price.is_(None), SalesData.cost_price == 0),
    )
    if operation_types is not None:
        query = query.filter(SalesData.operation_type.in_(tuple(operation_types)))

    candidate_sales = query.all()
    updated_count = 0
    matches_by_nm_id = 0
    matches_by_sku = 0

    for sale in candidate_sales:
        nm_id = _normalized_key(sale.nm_id)
        sku = _normalized_key(sale.sku)
        if nm_id and nm_id in cost_price_map:
            _apply_row_cost_metrics(sale, cost_price_map[nm_id])
            matches_by_nm_id += 1
            updated_count += 1
            continue
        if sku and sku in cost_price_map:
            _apply_row_cost_metrics(sale, cost_price_map[sku])
            matches_by_sku += 1
            updated_count += 1

    return CostPriceApplyResult(
        updated_count=updated_count,
        matches_by_nm_id=matches_by_nm_id,
        matches_by_sku=matches_by_sku,
        candidates_count=len(candidate_sales),
        cost_prices_count=len(cost_price_map),
    )
