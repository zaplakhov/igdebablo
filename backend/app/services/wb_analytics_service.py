"""
Сервис для аналитики данных Wildberries
"""
from sqlalchemy.orm import Session
from datetime import date
from typing import Optional, Dict, List

from app.models.sales_data import SalesData
import logging

logger = logging.getLogger(__name__)


class WBAnalyticsService:
    """Сервис для аналитики данных WB"""

    @staticmethod
    def analyze_sales_data(
        db: Session,
        user_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        wb_account_id: Optional[int] = None,
    ):
        """
        Детальный анализ данных о продажах для отладки

        Args:
            db: Сессия БД
            user_id: ID пользователя (None = все пользователи для админа)
            date_from: Дата начала
            date_to: Дата окончания
            wb_account_id: ID аккаунта WB

        Returns:
            SalesAnalysisResponse с детальной статистикой
        """
        # Строим запрос
        query = db.query(SalesData)

        if user_id:
            query = query.filter(SalesData.user_id == user_id)
        if wb_account_id:
            query = query.filter(SalesData.wb_account_id == wb_account_id)
        if date_from:
            query = query.filter(SalesData.sale_dt >= date_from)
        if date_to:
            query = query.filter(SalesData.sale_dt <= date_to)

        all_sales = query.all()
        logger.info(f"WB Analysis: Получено {len(all_sales)} записей для анализа")

        # 1. Summary
        summary = {
            "total_records": len(all_sales),
            "unique_by_srid": len(set(s.srid for s in all_sales if s.srid)),
            "date_range": {
                "min": min((s.sale_dt for s in all_sales)) if all_sales else None,
                "max": max((s.sale_dt for s in all_sales)) if all_sales else None,
            },
            "unique_nm_ids": len(set(s.nm_id for s in all_sales)),
            "total_amount": float(sum((s.price or 0) * s.quantity for s in all_sales)),
        }

        # 2. Operation types distribution
        op_types = {}
        for sale in all_sales:
            op_type = sale.operation_type or "unknown"
            if op_type not in op_types:
                op_types[op_type] = {"count": 0, "examples": []}
            op_types[op_type]["count"] += 1
            if len(op_types[op_type]["examples"]) < 5:
                op_types[op_type]["examples"].append({
                    "id": sale.id, "nm_id": sale.nm_id, "sale_dt": sale.sale_dt.isoformat(),
                    "price": float(sale.price), "quantity": sale.quantity,
                    "operation_type": op_type, "payment_reason": sale.payment_reason
                })

        # 3. Payment reason distribution
        payment_reason_dist = {}
        for sale in all_sales:
            pr = sale.payment_reason or "unknown"
            if pr not in payment_reason_dist:
                payment_reason_dist[pr] = 0
            payment_reason_dist[pr] += 1

        # 4. Quantity distribution
        quantity_dist = {"positive": 0, "negative": 0, "zero": 0, "examples": []}
        for sale in all_sales:
            if sale.quantity > 0:
                quantity_dist["positive"] += 1
            elif sale.quantity < 0:
                quantity_dist["negative"] += 1
            else:
                quantity_dist["zero"] += 1
            if len(quantity_dist["examples"]) < 10:
                quantity_dist["examples"].append({
                    "id": sale.id, "quantity": sale.quantity, "price": float(sale.price),
                    "nm_id": sale.nm_id, "sale_dt": sale.sale_dt.isoformat()
                })

        # 5. Price/Quantity combinations
        price_qty = {}
        for sale in all_sales:
            sale_price = float(sale.price or 0)
            qty = sale.quantity
            key = f"price_{sale_price}_qty_{qty}"
            if key not in price_qty:
                price_qty[key] = 0
            price_qty[key] += 1

        # 6. Expenses distribution
        expenses_dist = {}
        for sale in all_sales:
            has_commission = (sale.commission or 0) != 0
            has_logistics = (sale.logistics or 0) != 0
            has_storage = (sale.storage_fee or 0) != 0
            has_penalty = (sale.penalty or 0) != 0

            if has_commission:
                expenses_dist["has_commission"] = expenses_dist.get("has_commission", 0) + 1
            if has_logistics:
                expenses_dist["has_logistics"] = expenses_dist.get("has_logistics", 0) + 1
            if has_storage:
                expenses_dist["has_storage"] = expenses_dist.get("has_storage", 0) + 1
            if has_penalty:
                expenses_dist["has_penalty"] = expenses_dist.get("has_penalty", 0) + 1

        # 7. Delivery type distribution
        delivery_dist = {}
        for sale in all_sales:
            dt = sale.delivery_type or "NULL"
            if dt not in delivery_dist:
                delivery_dist[dt] = 0
            delivery_dist[dt] += 1

        # 8. Duplication analysis
        srid_groups = {}
        for sale in all_sales:
            if sale.srid:
                if sale.srid not in srid_groups:
                    srid_groups[sale.srid] = []
                srid_groups[sale.srid].append(sale)

        dup_analysis = {
            "by_srid": {
                "total_groups": len(srid_groups),
                "total_records": len(all_sales),
                "duplicate_records": len(all_sales) - len(srid_groups),
            }
        }

        # 9. Date distribution
        date_dist = {}
        for sale in all_sales:
            dt_str = sale.sale_dt.isoformat()
            if dt_str not in date_dist:
                date_dist[dt_str] = 0
            date_dist[dt_str] += 1

        # 10. Examples by category
        examples_by_cat = {
            "sale": [],
            "return": [],
            "logistics_delivery": [],
            "logistics_return": [],
            "reimbursement": [],
            "other": []
        }

        for sale in all_sales:
            op_type = sale.operation_type or "other"
            if op_type in examples_by_cat and len(examples_by_cat[op_type]) < 5:
                examples_by_cat[op_type].append({
                    "id": sale.id, "nm_id": sale.nm_id, "sale_dt": sale.sale_dt.isoformat(),
                    "price": float(sale.price), "quantity": sale.quantity,
                    "payment_reason": sale.payment_reason, "document_type": sale.document_type,
                    "srid": sale.srid
                })

        logger.info(f"WB Analysis завершен. Всего записей: {len(all_sales)}")

        return {
            "summary": summary,
            "operation_types_distribution": op_types,
            "payment_reason_distribution": payment_reason_dist,
            "quantity_distribution": quantity_dist,
            "price_quantity_combinations": price_qty,
            "expenses_distribution": expenses_dist,
            "delivery_type_distribution": delivery_dist,
            "duplication_analysis": dup_analysis,
            "financial_fields_analysis": {},
            "date_distribution": date_dist,
            "examples_by_category": examples_by_cat,
        }
