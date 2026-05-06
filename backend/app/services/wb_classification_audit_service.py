"""Аудит качества классификации финансовых строк WB."""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.sales_data import SalesData
from app.models.sync_log import SyncLog
from app.models.wb_account import WBAccount
from app.schemas.wb import WBClassificationAuditExample, WBClassificationAuditResponse


UNKNOWN_TYPES = {"", "other", "unknown", "unclassified_money_flow"}


class WBClassificationAuditService:
    """Собирает понятный статус: все ли денежные строки WB попали в учет."""

    @classmethod
    def build_audit(
        cls,
        db: Session,
        *,
        user_id: int,
        date_from: date,
        date_to: date,
        wb_account_id: Optional[int] = None,
    ) -> WBClassificationAuditResponse:
        account_ids = cls._get_account_ids(db, user_id, wb_account_id)
        if not account_ids:
            return WBClassificationAuditResponse(
                status="warn",
                total_rows=0,
                classified_rows=0,
                sale_inferred_rows=0,
                unclassified_money_flow_rows=0,
                other_rows=0,
                other_money_rows=0,
                needs_review_rows=0,
                money_outside_pnl="0.00",
                reconciliation_status="not_available",
            )

        rows = (
            db.query(SalesData)
            .filter(
                SalesData.user_id == user_id,
                SalesData.wb_account_id.in_(account_ids),
                SalesData.sale_dt >= date_from,
                SalesData.sale_dt <= date_to,
            )
            .all()
        )

        total_rows = len(rows)
        classified_rows = 0
        sale_inferred_rows = 0
        unclassified_money_flow_rows = 0
        other_rows = 0
        other_money_rows = 0
        needs_review_rows = 0
        money_outside_pnl = Decimal("0")
        source_api_distribution: dict[str, int] = {}
        candidates: list[tuple[int, Decimal, SalesData]] = []

        for row in rows:
            op_type = cls._op_type(row)
            money_value = cls._row_money_value(row)
            source_api = str(getattr(row, "source_api", None) or "unknown")
            source_api_distribution[source_api] = source_api_distribution.get(source_api, 0) + 1

            if op_type not in {"", "other", "unknown"}:
                classified_rows += 1
            if op_type == "sale_inferred":
                sale_inferred_rows += 1
            if op_type == "unclassified_money_flow":
                unclassified_money_flow_rows += 1
            if op_type == "other":
                other_rows += 1
                if money_value != Decimal("0"):
                    other_money_rows += 1
            if bool(getattr(row, "needs_classification_review", False)):
                needs_review_rows += 1

            is_pnl_included = cls._is_pnl_included(row)
            if (not is_pnl_included or op_type in UNKNOWN_TYPES) and money_value != Decimal("0"):
                money_outside_pnl += money_value
                candidates.append((1, money_value, row))
            elif op_type == "sale_inferred" or bool(getattr(row, "needs_classification_review", False)):
                candidates.append((0, money_value, row))

        reconciliation_status, reconciliation_details = cls._latest_reconciliation(
            db,
            account_ids=account_ids,
            date_from=date_from,
            date_to=date_to,
        )

        status = cls._status(
            other_money_rows=other_money_rows,
            money_outside_pnl=money_outside_pnl,
            needs_review_rows=needs_review_rows,
            reconciliation_status=reconciliation_status,
        )

        examples = [
            cls._example(row, money_value)
            for _, money_value, row in sorted(candidates, key=lambda item: (item[0], item[1]), reverse=True)[:10]
        ]

        return WBClassificationAuditResponse(
            status=status,
            total_rows=total_rows,
            classified_rows=classified_rows,
            sale_inferred_rows=sale_inferred_rows,
            unclassified_money_flow_rows=unclassified_money_flow_rows,
            other_rows=other_rows,
            other_money_rows=other_money_rows,
            needs_review_rows=needs_review_rows,
            money_outside_pnl=cls._money(money_outside_pnl),
            source_api_distribution=source_api_distribution,
            reconciliation_status=reconciliation_status,
            reconciliation_details=reconciliation_details,
            examples=examples,
        )

    @staticmethod
    def _get_account_ids(db: Session, user_id: int, wb_account_id: Optional[int]) -> list[int]:
        query = db.query(WBAccount.id).filter(WBAccount.user_id == user_id)
        if wb_account_id is not None:
            query = query.filter(WBAccount.id == wb_account_id)
        return [account_id for (account_id,) in query.all()]

    @staticmethod
    def _op_type(row: SalesData) -> str:
        return str(getattr(row, "operation_type", "") or "").lower()

    @staticmethod
    def _decimal(value) -> Decimal:
        if value is None or value == "":
            return Decimal("0")
        if isinstance(value, Decimal):
            return value
        return Decimal(str(value))

    @classmethod
    def _row_money_value(cls, row: SalesData) -> Decimal:
        quantity = abs(int(getattr(row, "quantity", 0) or 0)) or 1
        retail_amount = abs(cls._decimal(getattr(row, "retail_amount", None)))
        gross = retail_amount or abs(cls._decimal(getattr(row, "price", None))) * Decimal(quantity)
        payout = abs(cls._decimal(getattr(row, "for_pay_amount", None)))
        expenses = sum(
            (
                abs(cls._decimal(getattr(row, field_name, None)))
                for field_name in (
                    "commission",
                    "logistics",
                    "delivery_service",
                    "paid_acceptance",
                    "storage_fee",
                    "deduction",
                    "penalty",
                    "acquiring_fee",
                    "additional_payment",
                    "cashback_commission_change",
                )
            ),
            Decimal("0"),
        )
        if gross != Decimal("0"):
            return gross
        if payout != Decimal("0"):
            return payout
        return expenses

    @staticmethod
    def _is_pnl_included(row: SalesData) -> bool:
        value = getattr(row, "is_pnl_included", True)
        return True if value is None else bool(value)

    @classmethod
    def _latest_reconciliation(
        cls,
        db: Session,
        *,
        account_ids: list[int],
        date_from: date,
        date_to: date,
    ) -> tuple[str, dict[str, str]]:
        try:
            log = (
                db.query(SyncLog)
                .filter(
                    SyncLog.wb_account_id.in_(account_ids),
                    SyncLog.endpoint == "finance_reconciliation",
                    SyncLog.date_from <= date_to,
                    SyncLog.date_to >= date_from,
                )
                .order_by(SyncLog.created_at.desc(), SyncLog.id.desc())
                .first()
            )
        except SQLAlchemyError:
            return "not_available", {}

        if not log:
            return "not_available", {}

        details: dict[str, str] = {}
        if log.error_message:
            try:
                parsed = json.loads(str(log.error_message))
                if isinstance(parsed, dict):
                    details = {str(key): str(value) for key, value in parsed.items()}
            except json.JSONDecodeError:
                details = {"message": str(log.error_message)}

        if log.status == "success":
            return "reconciled", details
        return str(log.error_code or "reconciliation_failed"), details

    @staticmethod
    def _status(
        *,
        other_money_rows: int,
        money_outside_pnl: Decimal,
        needs_review_rows: int,
        reconciliation_status: str,
    ) -> str:
        if other_money_rows > 0 or money_outside_pnl > Decimal("0") or reconciliation_status == "reconciliation_failed":
            return "critical"
        if needs_review_rows > 0 or reconciliation_status == "not_available":
            return "warn"
        return "ok"

    @classmethod
    def _example(cls, row: SalesData, money_value: Decimal) -> WBClassificationAuditExample:
        return WBClassificationAuditExample(
            id=int(row.id),
            sale_dt=row.sale_dt,
            nm_id=str(getattr(row, "nm_id", "") or ""),
            sku=getattr(row, "sku", None),
            operation_type=getattr(row, "operation_type", None),
            payment_reason=getattr(row, "payment_reason", None),
            document_type=getattr(row, "document_type", None),
            wb_rrd_id=getattr(row, "wb_rrd_id", None),
            srid=getattr(row, "srid", None),
            money_value=cls._money(money_value),
            classification_reason=getattr(row, "classification_reason", None),
        )

    @staticmethod
    def _money(value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
