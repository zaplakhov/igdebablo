"""
Module: alert_service
Role: Rule-based seller-safety evaluator с dedupe, cooldown и recovery
Source of Truth: backend/app/services/alert_service.py
Uses: app.models.sales_data:SalesData:true, app.services.notification_service:NotificationService:true, app.services.metrics_service:MetricsService:true
Used by: backend/app/api/notifications.py:check_alerts:true, backend/app/services/cron_service.py:check_all_alerts:true
Glossary: ai/glossary/analytics.md
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, cast

from sqlalchemy.orm import Session

from app.models.notification import NotificationLog
from app.models.sales_data import SalesData
from app.models.user import User
from app.models.wb_account import WBAccount
from app.services.metrics_service import MetricsService
from app.services.notification_service import NotificationService
from app.services.telegram_service import TelegramService


class AlertService:
    MANAGED_RULES = {
        "critical_net_loss",
        "profit_drop",
        "ad_cost_overrun",
        "expense_spike",
        "returns_spike",
        "sku_bleeding",
        "silent_profit_erosion",
        "thin_margin_alert",
        "payout_gap_alert",
        "unclassified_money_flow_alert",
        "cpc_spike_alert",
        "negative_days_cluster_alert",
        "data_confidence_alert",
    }

    @classmethod
    async def check_thresholds(cls, db: Session, user_id: int, wb_account_id: Optional[int] = None) -> List[Dict[str, Any]]:
        user = cast(Optional[User], db.query(User).filter(User.id == user_id, User.is_active == True).first())
        if not user:
            return []
        settings = NotificationService.ensure_user_settings(db, user_id)
        rules = NotificationService.get_rule_map(settings)
        if not cast(bool, cast(Any, settings).is_active):
            return []
        telegram_service = TelegramService()
        evaluations = cls._evaluate_rules(db, user_id, rules, wb_account_id=wb_account_id)
        results = []
        for event in evaluations["active"]:
            event = cls._with_human_payload(event)
            latest = NotificationService.get_latest_log(db, user_id, event["fingerprint"])
            if cls._should_emit(latest, event):
                if latest and cast(Any, latest).state == "open":
                    event["repeat_count"] = int(cast(Any, latest).repeat_count or 0) + 1
                result = await NotificationService.deliver_event(db, user, event, telegram_service=telegram_service)
                results.append(result.model_dump())
        for recovery in cls._build_recoveries(db, user_id, evaluations["safe"]):
            recovery = cls._with_human_payload(recovery)
            result = await NotificationService.deliver_event(db, user, recovery, telegram_service=telegram_service)
            results.append(result.model_dump())
        cast(Any, settings).last_check_at = NotificationService._utcnow()
        db.commit()
        return results

    @classmethod
    def _evaluate_rules(cls, db: Session, user_id: int, rules: Dict[str, Dict[str, Any]], wb_account_id: Optional[int] = None) -> Dict[str, Any]:
        lookback = max(int(rule.get("lookback_days", 1)) for rule in rules.values())
        query = db.query(SalesData).filter(SalesData.user_id == user_id, SalesData.sale_dt >= date.today() - timedelta(days=lookback))
        all_rows = query.all()
        all_sales = [cast(Any, row) for row in all_rows]
        if wb_account_id is not None:
            query = query.filter(SalesData.wb_account_id == wb_account_id)
        rows = query.all()
        sales = [cast(Any, row) for row in rows]
        account_query = db.query(WBAccount).filter(WBAccount.user_id == user_id)
        if wb_account_id is not None:
            account_query = account_query.filter(WBAccount.id == wb_account_id)
        account_rows = account_query.all()
        account_labels = {str(cast(Any, row).id): cast(str, cast(Any, row).seller_id or f"account:{cast(Any, row).id}") for row in account_rows}
        active: List[Dict[str, Any]] = []
        safe: set[str] = set()
        seller_sales = all_sales
        account_sales = sales if wb_account_id is not None else all_sales
        if rules["critical_net_loss"].get("is_enabled", True):
            event = cls._critical_net_loss(user_id, seller_sales, rules["critical_net_loss"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("critical_net_loss", "seller", str(user_id), rules["critical_net_loss"]))
            account_state = cls._account_rule_events(account_sales, "critical_net_loss", rules["critical_net_loss"], account_labels, cls._critical_net_loss_account)
            active.extend(account_state["active"])
            safe.update(account_state["safe"])
        if rules["profit_drop"].get("is_enabled", True):
            event = cls._profit_drop(user_id, seller_sales, rules["profit_drop"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("profit_drop", "seller", str(user_id), rules["profit_drop"]))
        if rules["ad_cost_overrun"].get("is_enabled", True):
            event = cls._ad_cost_overrun(user_id, seller_sales, rules["ad_cost_overrun"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("ad_cost_overrun", "seller", str(user_id), rules["ad_cost_overrun"]))
            account_state = cls._account_rule_events(account_sales, "ad_cost_overrun", rules["ad_cost_overrun"], account_labels, cls._ad_cost_overrun_account)
            active.extend(account_state["active"])
            safe.update(account_state["safe"])
        if rules["expense_spike"].get("is_enabled", True):
            event = cls._expense_spike(user_id, seller_sales, rules["expense_spike"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("expense_spike", "seller", str(user_id), rules["expense_spike"]))
        if rules["returns_spike"].get("is_enabled", True):
            event = cls._returns_spike(user_id, seller_sales, rules["returns_spike"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("returns_spike", "seller", str(user_id), rules["returns_spike"]))
        if rules["sku_bleeding"].get("is_enabled", True):
            sku_state = cls._sku_bleeding(account_sales, rules["sku_bleeding"])
            active.extend(sku_state["active"])
            safe.update(sku_state["safe"])
        if rules["silent_profit_erosion"].get("is_enabled", True):
            event = cls._silent_profit_erosion(user_id, seller_sales, rules["silent_profit_erosion"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("silent_profit_erosion", "seller", str(user_id), rules["silent_profit_erosion"]))
        if rules["thin_margin_alert"].get("is_enabled", True):
            event = cls._thin_margin_alert(user_id, seller_sales, rules["thin_margin_alert"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("thin_margin_alert", "seller", str(user_id), rules["thin_margin_alert"]))
        if rules["payout_gap_alert"].get("is_enabled", True):
            event = cls._payout_gap_alert(user_id, seller_sales, rules["payout_gap_alert"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("payout_gap_alert", "seller", str(user_id), rules["payout_gap_alert"]))
        if rules["unclassified_money_flow_alert"].get("is_enabled", True):
            event = cls._unclassified_money_flow_alert(user_id, seller_sales, rules["unclassified_money_flow_alert"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("unclassified_money_flow_alert", "seller", str(user_id), rules["unclassified_money_flow_alert"]))
        if rules["cpc_spike_alert"].get("is_enabled", True):
            event = cls._cpc_spike_alert(user_id, seller_sales, rules["cpc_spike_alert"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("cpc_spike_alert", "seller", str(user_id), rules["cpc_spike_alert"]))
        if rules["negative_days_cluster_alert"].get("is_enabled", True):
            event = cls._negative_days_cluster_alert(user_id, seller_sales, rules["negative_days_cluster_alert"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("negative_days_cluster_alert", "seller", str(user_id), rules["negative_days_cluster_alert"]))
        if rules["data_confidence_alert"].get("is_enabled", True):
            event = cls._data_confidence_alert(user_id, seller_sales, rules["data_confidence_alert"])
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint("data_confidence_alert", "seller", str(user_id), rules["data_confidence_alert"]))
        return {"active": active, "safe": safe}

    @classmethod
    def _group_sales_by_account(cls, sales: List[Any]) -> Dict[str, List[Any]]:
        groups: Dict[str, List[Any]] = defaultdict(list)
        for row in sales:
            account_id = getattr(row, "wb_account_id", None)
            if account_id is not None:
                groups[str(account_id)].append(row)
        return groups

    @classmethod
    def _account_rule_events(
        cls,
        sales: List[Any],
        rule_code: str,
        rule: Dict[str, Any],
        account_labels: Dict[str, str],
        builder,
    ) -> Dict[str, Any]:
        active: List[Dict[str, Any]] = []
        safe: set[str] = set()
        grouped_sales = cls._group_sales_by_account(sales)
        for account_id in account_labels:
            items = grouped_sales.get(account_id, [])
            event = builder(account_id, account_labels.get(account_id, f"account:{account_id}"), items, rule)
            if event:
                active.append(event)
            else:
                safe.add(cls._fingerprint(rule_code, "account", account_id, rule))
        return {"active": active, "safe": safe}

    @staticmethod
    def _fingerprint(rule_code: str, scope_type: str, scope_key: str, rule: Dict[str, Any]) -> str:
        return f"{rule_code}:{scope_type}:{scope_key}:rolling_{int(rule.get('lookback_days', 1))}d"

    @staticmethod
    def _window_days(rule: Dict[str, Any]) -> int:
        return max(int(rule.get("lookback_days", 1)), 1)

    @classmethod
    def _split_current_and_baseline(cls, sales: List[Any], rule: Dict[str, Any]) -> tuple[List[Any], List[Any]]:
        lookback_days = cls._window_days(rule)
        baseline_days = max(int(rule.get("baseline_window_days") or 0), 0)
        if not sales:
            return [], []

        latest_sale_dt = max(getattr(row, "sale_dt", date.today()) or date.today() for row in sales)
        current_start = latest_sale_dt - timedelta(days=lookback_days - 1)
        baseline_end = current_start - timedelta(days=1)
        baseline_start = baseline_end - timedelta(days=baseline_days - 1) if baseline_days > 0 else baseline_end

        current_sales = [row for row in sales if (getattr(row, "sale_dt", latest_sale_dt) or latest_sale_dt) >= current_start]
        baseline_sales = []
        if baseline_days > 0:
            baseline_sales = [
                row
                for row in sales
                if baseline_start <= (getattr(row, "sale_dt", latest_sale_dt) or latest_sale_dt) <= baseline_end
            ]
        return current_sales, baseline_sales

    @staticmethod
    def _kpis(sales: List[Any]) -> Dict[str, Any]:
        advertising = sum(float(getattr(row, "advertising", 0) or 0) for row in sales)
        return MetricsService.calculate_all_kpis(sales, advertising_total=Decimal(str(advertising)))

    @classmethod
    def _effective_threshold_below(
        cls,
        current_value: float,
        baseline_value: Optional[float],
        rule: Dict[str, Any],
    ) -> tuple[bool, Optional[float]]:
        threshold_mode = str(rule.get("threshold_mode") or "static")
        static_threshold = float(rule.get("threshold", 0) or 0)
        if threshold_mode != "baseline_relative" or baseline_value is None or baseline_value <= 0:
            return current_value < static_threshold, static_threshold

        baseline_ratio = float(rule.get("baseline_ratio", 1.0) or 1.0)
        relative_threshold = baseline_value * baseline_ratio
        effective_threshold = max(static_threshold, relative_threshold) if static_threshold > 0 else relative_threshold
        return current_value < effective_threshold, effective_threshold

    @classmethod
    def _effective_threshold_above(
        cls,
        current_value: float,
        baseline_value: Optional[float],
        rule: Dict[str, Any],
    ) -> tuple[bool, Optional[float]]:
        threshold_mode = str(rule.get("threshold_mode") or "static")
        static_threshold = float(rule.get("threshold", 0) or 0)
        if threshold_mode != "baseline_relative" or baseline_value is None or baseline_value <= 0:
            return current_value > static_threshold, static_threshold

        baseline_ratio = float(rule.get("baseline_ratio", 1.0) or 1.0)
        relative_threshold = baseline_value * baseline_ratio
        effective_threshold = max(static_threshold, relative_threshold)
        return current_value > effective_threshold, effective_threshold

    @classmethod
    def _critical_net_loss(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        advertising = sum(float(getattr(row, "advertising", 0) or 0) for row in sales)
        kpis = MetricsService.calculate_all_kpis(sales, advertising_total=Decimal(str(advertising)))
        gross_profit = float(kpis["gross_profit"])
        if gross_profit >= float(rule.get("threshold", 0)):
            return None
        return {"rule_code": "critical_net_loss", "severity": "critical", "state": "open", "title": rule["title"], "summary": f"Валовая прибыль за {rule['lookback_days']} дн. ушла в минус: {gross_profit:.2f}.", "message": f"Seller-safety: валовая прибыль {gross_profit:.2f} за последние {rule['lookback_days']} дн.", "fingerprint": cls._fingerprint("critical_net_loss", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "gross_profit": round(gross_profit, 2), "revenue": float(kpis["revenue"]), "sample_count": len(sales), "next_steps": ["Проверьте прибыльные SKU", "Оцените рост расходов", "Сверьте себестоимость"]}}

    @classmethod
    def _critical_net_loss_account(cls, account_id: str, account_label: str, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        advertising = sum(float(getattr(row, "advertising", 0) or 0) for row in sales)
        kpis = MetricsService.calculate_all_kpis(sales, advertising_total=Decimal(str(advertising)))
        gross_profit = float(kpis["gross_profit"])
        if gross_profit >= float(rule.get("threshold", 0)):
            return None
        account_rule = {**rule, "rule_code": "critical_net_loss"}
        return {"rule_code": "critical_net_loss", "severity": "critical", "state": "open", "title": f"{rule['title']} по аккаунту", "summary": f"Аккаунт {account_label} ушел в минус на {gross_profit:.2f} за {rule['lookback_days']} дн.", "message": f"Seller-safety: аккаунт {account_label} ушел в минус ({gross_profit:.2f}).", "fingerprint": cls._fingerprint("critical_net_loss", "account", account_id, account_rule), "scope_type": "account", "scope_key": account_id, "scope_label": account_label, "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "gross_profit": round(gross_profit, 2), "revenue": float(kpis["revenue"]), "sample_count": len(sales), "next_steps": ["Проверьте кампании аккаунта", "Сверьте расходы аккаунта", "Ограничьте убыточные SKU"]}}

    @classmethod
    def _profit_drop(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        current_sales, baseline_sales = cls._split_current_and_baseline(sales, rule)
        if len(current_sales) < int(rule.get("sample_guard", 1)):
            return None
        kpis = cls._kpis(current_sales)
        gross_profit = float(kpis["gross_profit"])
        baseline_profit = float(cls._kpis(baseline_sales)["gross_profit"]) if baseline_sales else None
        is_below_threshold, effective_threshold = cls._effective_threshold_below(gross_profit, baseline_profit, rule)
        if gross_profit <= 0 or not is_below_threshold:
            return None
        summary = f"Прибыль упала до {gross_profit:.2f} за {rule['lookback_days']} дн."
        if baseline_profit is not None and effective_threshold is not None and str(rule.get("threshold_mode")) == "baseline_relative":
            summary = f"Прибыль упала до {gross_profit:.2f} при базе {baseline_profit:.2f}; тревога ниже {effective_threshold:.2f}."
        return {"rule_code": "profit_drop", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": summary, "message": f"Seller-safety: прибыль просела до {gross_profit:.2f} и приближается к опасной зоне.", "fingerprint": cls._fingerprint("profit_drop", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "gross_profit": round(gross_profit, 2), "baseline_profit": round(baseline_profit, 2) if baseline_profit is not None else None, "threshold_mode": rule.get("threshold_mode", "static"), "effective_threshold": round(effective_threshold, 2) if effective_threshold is not None else None, "next_steps": ["Проверьте динамику прибыли", "Сверьте рекламные расходы", "Проверьте убыточные SKU"]}}

    @classmethod
    def _ad_cost_overrun(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        advertising = sum(float(getattr(row, "advertising", 0) or 0) for row in sales)
        kpis = MetricsService.calculate_all_kpis(sales, advertising_total=Decimal(str(advertising)))
        revenue = float(kpis["revenue"])
        if revenue <= 0:
            return None
        ratio = advertising / revenue
        if ratio <= float(rule.get("threshold", 0.25)):
            return None
        return {"rule_code": "ad_cost_overrun", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"Реклама съедает {ratio:.1%} выручки за {rule['lookback_days']} дн.", "message": f"Seller-safety: доля рекламы {ratio:.1%} превысила лимит.", "fingerprint": cls._fingerprint("ad_cost_overrun", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "advertising_ratio": f"{ratio:.1%}", "revenue": round(revenue, 2), "gross_profit": float(kpis["gross_profit"]), "next_steps": ["Проверьте рекламные кампании", "Отключите неэффективные SKU", "Сравните CPC и маржу"]}}

    @classmethod
    def _ad_cost_overrun_account(cls, account_id: str, account_label: str, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        advertising = sum(float(getattr(row, "advertising", 0) or 0) for row in sales)
        kpis = MetricsService.calculate_all_kpis(sales, advertising_total=Decimal(str(advertising)))
        revenue = float(kpis["revenue"])
        if revenue <= 0:
            return None
        ratio = advertising / revenue
        if ratio <= float(rule.get("threshold", 0.25)):
            return None
        account_rule = {**rule, "rule_code": "ad_cost_overrun"}
        return {"rule_code": "ad_cost_overrun", "severity": rule["severity"], "state": "open", "title": f"{rule['title']} по аккаунту", "summary": f"Аккаунт {account_label}: реклама съедает {ratio:.1%} выручки.", "message": f"Seller-safety: аккаунт {account_label} превысил рекламный лимит ({ratio:.1%}).", "fingerprint": cls._fingerprint("ad_cost_overrun", "account", account_id, account_rule), "scope_type": "account", "scope_key": account_id, "scope_label": account_label, "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "advertising_ratio": f"{ratio:.1%}", "revenue": round(revenue, 2), "gross_profit": float(kpis["gross_profit"]), "next_steps": ["Снизьте ставки по аккаунту", "Проверьте кампании аккаунта", "Сверьте маржу SKU"]}}

    @classmethod
    def _expense_spike(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        current_sales, baseline_sales = cls._split_current_and_baseline(sales, rule)
        if len(current_sales) < int(rule.get("sample_guard", 1)):
            return None
        revenue = sum(float(getattr(row, "price", 0) or 0) * abs(float(getattr(row, "quantity", 0) or 0)) for row in current_sales)
        if revenue <= 0:
            return None
        expenses = sum(
            float(getattr(row, "commission", 0) or 0)
            + float(getattr(row, "logistics", 0) or 0)
            + float(getattr(row, "storage_fee", 0) or 0)
            + abs(float(getattr(row, "penalty", 0) or 0))
            + float(getattr(row, "acquiring_fee", 0) or 0)
            for row in current_sales
        )
        ratio = expenses / revenue
        baseline_ratio = None
        if baseline_sales:
            baseline_revenue = sum(float(getattr(row, "price", 0) or 0) * abs(float(getattr(row, "quantity", 0) or 0)) for row in baseline_sales)
            if baseline_revenue > 0:
                baseline_expenses = sum(
                    float(getattr(row, "commission", 0) or 0)
                    + float(getattr(row, "logistics", 0) or 0)
                    + float(getattr(row, "storage_fee", 0) or 0)
                    + abs(float(getattr(row, "penalty", 0) or 0))
                    + float(getattr(row, "acquiring_fee", 0) or 0)
                    for row in baseline_sales
                )
                baseline_ratio = baseline_expenses / baseline_revenue
        is_above_threshold, effective_threshold = cls._effective_threshold_above(ratio, baseline_ratio, rule)
        if not is_above_threshold:
            return None
        return {"rule_code": "expense_spike", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"Прочие расходы достигли {ratio:.1%} от выручки.", "message": f"Seller-safety: логистика, комиссии и штрафы выросли до {ratio:.1%} выручки.", "fingerprint": cls._fingerprint("expense_spike", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "expense_ratio": f"{ratio:.1%}", "baseline_expense_ratio": f"{baseline_ratio:.1%}" if baseline_ratio is not None else None, "threshold_mode": rule.get("threshold_mode", "static"), "effective_threshold": f"{effective_threshold:.1%}" if effective_threshold is not None else None, "next_steps": ["Проверьте логистику", "Сверьте штрафы и хранение", "Сравните комиссию WB"]}}

    @classmethod
    def _returns_spike(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        current_sales, baseline_sales = cls._split_current_and_baseline(sales, rule)
        if len(current_sales) < int(rule.get("sample_guard", 1)):
            return None
        total_items = sum(abs(float(getattr(row, "quantity", 0) or 0)) for row in current_sales)
        if total_items <= 0:
            return None
        return_items = sum(
            abs(float(getattr(row, "quantity", 0) or 0))
            for row in current_sales
            if str(getattr(row, "operation_type", "") or "").lower() == "return" or float(getattr(row, "quantity", 0) or 0) < 0
        )
        ratio = return_items / total_items
        baseline_ratio = None
        if baseline_sales:
            baseline_total = sum(abs(float(getattr(row, "quantity", 0) or 0)) for row in baseline_sales)
            if baseline_total > 0:
                baseline_returns = sum(
                    abs(float(getattr(row, "quantity", 0) or 0))
                    for row in baseline_sales
                    if str(getattr(row, "operation_type", "") or "").lower() == "return" or float(getattr(row, "quantity", 0) or 0) < 0
                )
                baseline_ratio = baseline_returns / baseline_total
        is_above_threshold, effective_threshold = cls._effective_threshold_above(ratio, baseline_ratio, rule)
        if not is_above_threshold:
            return None
        return {"rule_code": "returns_spike", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"Возвраты достигли {ratio:.1%} от объема за {rule['lookback_days']} дн.", "message": f"Seller-safety: доля возвратов выросла до {ratio:.1%}.", "fingerprint": cls._fingerprint("returns_spike", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "returns_ratio": f"{ratio:.1%}", "baseline_returns_ratio": f"{baseline_ratio:.1%}" if baseline_ratio is not None else None, "threshold_mode": rule.get("threshold_mode", "static"), "effective_threshold": f"{effective_threshold:.1%}" if effective_threshold is not None else None, "next_steps": ["Проверьте карточки и контент", "Сверьте логистику возвратов", "Проверьте проблемные SKU"]}}

    @classmethod
    def _sku_bleeding(cls, sales: List[Any], rule: Dict[str, Any]) -> Dict[str, Any]:
        groups: Dict[str, List[Any]] = defaultdict(list)
        for row in sales:
            sku = str(getattr(row, "sku", None) or getattr(row, "nm_id", "")).strip()
            if not sku or sku.lower() in {"none", "null", "unknown", "nan", "0"}:
                continue
            groups[sku].append(row)
        active, safe = [], set()
        bleeding_skus: List[Dict[str, Any]] = []
        total_sample = 0
        for sku, items in groups.items():
            if len(items) < int(rule.get("sample_guard", 1)):
                continue
            total_profit = sum(float(getattr(item, "profit", 0) or 0) for item in items)
            avg_roi = sum(float(getattr(item, "roi", 0) or 0) for item in items) / len(items)
            total_sample += len(items)
            if abs(total_profit) < 1 and abs(avg_roi) < 1:
                continue
            if total_profit <= float(rule.get("threshold", -300)) or avg_roi <= 0:
                bleeding_skus.append({"sku": sku, "gross_profit": round(total_profit, 2), "avg_roi": round(avg_roi, 1), "sample_count": len(items)})

        fingerprint = cls._fingerprint("sku_bleeding", "seller", "aggregated", rule)
        if bleeding_skus:
            bleeding_skus = sorted(bleeding_skus, key=lambda item: (item["gross_profit"], item["avg_roi"]))
            active.append({
                "rule_code": "sku_bleeding",
                "severity": rule["severity"],
                "state": "open",
                "title": rule["title"],
                "summary": f"Найдено проблемных товаров: {len(bleeding_skus)}.",
                "message": "Seller-safety: несколько SKU тянут прибыль вниз.",
                "fingerprint": fingerprint,
                "scope_type": "seller",
                "scope_key": "aggregated",
                "scope_label": "Проблемные товары",
                "delivery_mode": rule["delivery_mode"],
                "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])),
                "payload": {
                    "period": f"{rule['lookback_days']}d",
                    "sample_count": total_sample,
                    "affected_count": len(bleeding_skus),
                    "top_skus": bleeding_skus[:10],
                    "next_steps": ["Откройте список таких товаров", "Проверьте цену", "Проверьте себестоимость и рекламу"],
                },
            })
        else:
            safe.add(fingerprint)
        return {"active": active, "safe": safe}

    @classmethod
    def _thin_margin_alert(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        kpis = cls._kpis(sales)
        revenue = float(kpis["revenue"])
        profit = float(kpis["gross_profit"])
        if revenue <= 0 or profit <= 0:
            return None
        margin = profit / revenue
        if margin >= float(rule.get("threshold", 0.05)):
            return None
        return {"rule_code": "thin_margin_alert", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"После расходов остается только {margin:.1%}.", "message": "Seller-safety: запас по прибыли почти закончился.", "fingerprint": cls._fingerprint("thin_margin_alert", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"margin_ratio": round(margin, 4)}}

    @classmethod
    def _payout_gap_alert(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        revenue = sum(float(getattr(row, "price", 0) or 0) * abs(float(getattr(row, "quantity", 0) or 0)) for row in sales)
        if revenue <= 0:
            return None
        payout = sum(float(getattr(row, "for_pay_amount", 0) or 0) for row in sales)
        ratio = payout / revenue
        if ratio >= float(rule.get("threshold", 0.55)):
            return None
        return {"rule_code": "payout_gap_alert", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": "По продажам все выглядит нормально, но к выплате приходит заметно меньше денег.", "message": "Seller-safety: обнаружен разрыв между продажами и выплатами.", "fingerprint": cls._fingerprint("payout_gap_alert", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"payout_ratio": round(ratio, 4), "revenue": round(revenue, 2), "for_pay_amount": round(payout, 2)}}

    @classmethod
    def _unclassified_money_flow_alert(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        flagged = [row for row in sales if str(getattr(row, "operation_type", "") or "").lower() in {"", "other", "unknown"}]
        ratio = len(flagged) / len(sales)
        if ratio < float(rule.get("threshold", 0.2)):
            return None
        return {"rule_code": "unclassified_money_flow_alert", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"Неочевидных операций: {len(flagged)} из {len(sales)}.", "message": "Seller-safety: есть операции, которые пока нельзя однозначно объяснить.", "fingerprint": cls._fingerprint("unclassified_money_flow_alert", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"unclassified_ratio": round(ratio, 4), "unclassified_count": len(flagged), "sample_count": len(sales)}}

    @classmethod
    def _cpc_spike_alert(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        current_sales, baseline_sales = cls._split_current_and_baseline(sales, rule)
        if len(current_sales) < int(rule.get("sample_guard", 1)):
            return None
        current_qty = sum(max(abs(float(getattr(row, "quantity", 0) or 0)), 0) for row in current_sales)
        if current_qty <= 0:
            return None
        current_cpc = sum(float(getattr(row, "advertising", 0) or 0) for row in current_sales) / current_qty
        baseline_cpc = None
        if baseline_sales:
            baseline_qty = sum(max(abs(float(getattr(row, "quantity", 0) or 0)), 0) for row in baseline_sales)
            if baseline_qty > 0:
                baseline_cpc = sum(float(getattr(row, "advertising", 0) or 0) for row in baseline_sales) / baseline_qty
        is_above, effective = cls._effective_threshold_above(current_cpc, baseline_cpc, rule)
        if not is_above:
            return None
        return {"rule_code": "cpc_spike_alert", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": "За привлечение покупателя вы платите заметно больше, чем раньше.", "message": "Seller-safety: стоимость рекламы резко выросла.", "fingerprint": cls._fingerprint("cpc_spike_alert", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"current_cpc": round(current_cpc, 2), "baseline_cpc": round(baseline_cpc, 2) if baseline_cpc is not None else None, "effective_threshold": round(effective, 2) if effective is not None else None}}

    @classmethod
    def _negative_days_cluster_alert(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        day_profit: Dict[date, float] = defaultdict(float)
        for row in sales:
            sale_day = cast(date, getattr(row, "sale_dt", date.today()) or date.today())
            day_profit[sale_day] += float(getattr(row, "profit", 0) or 0)
        negative_days = [day for day, profit in day_profit.items() if profit < 0]
        if len(negative_days) < int(rule.get("threshold", 2)):
            return None
        return {"rule_code": "negative_days_cluster_alert", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"Убыточных дней за период: {len(negative_days)}.", "message": "Seller-safety: в последние дни были продажи в минус.", "fingerprint": cls._fingerprint("negative_days_cluster_alert", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"negative_days": [day.isoformat() for day in sorted(negative_days)[-5:]], "negative_days_count": len(negative_days)}}

    @classmethod
    def _data_confidence_alert(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if len(sales) < int(rule.get("sample_guard", 1)):
            return None
        low_confidence = [row for row in sales if not getattr(row, "srid", None) or str(getattr(row, "operation_type", "") or "").lower() in {"", "other", "unknown"}]
        ratio = len(low_confidence) / len(sales)
        if ratio < float(rule.get("threshold", 0.15)):
            return None
        return {"rule_code": "data_confidence_alert", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": "Система видит не все детали по деньгам на уровне отдельных товаров.", "message": "Seller-safety: данные по выплатам пока неполные.", "fingerprint": cls._fingerprint("data_confidence_alert", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"low_confidence_ratio": round(ratio, 4), "sample_count": len(sales)}}

    @classmethod
    def _with_human_payload(cls, event: Dict[str, Any]) -> Dict[str, Any]:
        payload = cast(Dict[str, Any], event.get("payload") or {})
        rule_code = str(event.get("rule_code") or "")
        copy_map: Dict[str, Dict[str, Any]] = {
            "critical_net_loss": {"what_happened": "За последние несколько дней расходы стали больше, чем прибыль.", "why_it_matters": "Если ничего не менять, убыток продолжит расти.", "actions": ["Откройте проблемные товары", "Проверьте, что сильнее всего выросло: реклама, логистика или возвраты", "Поставьте на паузу самые слабые товары или кампании"], "cta": {"label": "Показать проблемные товары", "route": "/unit-economics"}},
            "thin_margin_alert": {"what_happened": "Вы еще не в минусе, но после всех расходов остается слишком мало.", "why_it_matters": "Любой новый рост расходов может быстро увести в убыток.", "actions": ["Проверьте самые дорогие расходы", "Посмотрите товары с самой слабой прибылью", "Сократите лишнюю рекламу"], "cta": {"label": "Показать, куда ушли деньги", "route": "/dashboard"}},
            "silent_profit_erosion": {"what_happened": "Вы еще не в минусе, но после всех расходов остается слишком мало.", "why_it_matters": "Любой новый рост расходов может быстро увести в убыток.", "actions": ["Проверьте самые дорогие расходы", "Посмотрите товары с самой слабой прибылью", "Сократите лишнюю рекламу"], "cta": {"label": "Показать, куда ушли деньги", "route": "/dashboard"}},
            "expense_spike": {"what_happened": "Комиссии, логистика или другие расходы выросли сильнее обычного.", "why_it_matters": "Даже при нормальных продажах прибыль будет быстро таять.", "actions": ["Проверьте, что выросло сильнее всего", "Откройте разбивку расходов", "Сверьте удержания WB"], "cta": {"label": "Показать, куда ушли деньги", "route": "/dashboard"}},
            "payout_gap_alert": {"what_happened": "По продажам все выглядит нормально, но к выплате приходит заметно меньше денег, чем ожидалось.", "why_it_matters": "Так можно неожиданно попасть в нехватку денег на закупку и рекламу.", "actions": ["Откройте выплаты и удержания", "Проверьте, где образовался разрыв", "Сверьте последние списания WB"], "cta": {"label": "Показать выплаты и удержания", "route": "/dashboard"}},
            "returns_spike": {"what_happened": "Покупатели стали чаще возвращать товар.", "why_it_matters": "Вы теряете не только продажу, но и деньги на логистике и обработке.", "actions": ["Проверьте проблемные товары", "Проверьте карточки и описание", "Сверьте, нет ли проблемы с качеством или размером"], "cta": {"label": "Показать проблемные товары", "route": "/unit-economics"}},
            "ad_cost_overrun": {"what_happened": "За привлечение покупателя вы платите заметно больше, чем раньше.", "why_it_matters": "Если так продолжится, реклама начнет съедать остаток прибыли.", "actions": ["Проверьте слабые кампании", "Отключите рекламу на товарах с маленькой прибылью", "Сравните расходы на рекламу и результат"], "cta": {"label": "Показать, куда ушли деньги", "route": "/dashboard"}},
            "cpc_spike_alert": {"what_happened": "За привлечение покупателя вы платите заметно больше, чем раньше.", "why_it_matters": "Если так продолжится, реклама начнет съедать остаток прибыли.", "actions": ["Проверьте слабые кампании", "Отключите рекламу на товарах с маленькой прибылью", "Сравните расходы на рекламу и результат"], "cta": {"label": "Показать, куда ушли деньги", "route": "/dashboard"}},
            "unclassified_money_flow_alert": {"what_happened": "Есть операции, по которым пока нельзя ясно показать, откуда взялись списания или выплаты.", "why_it_matters": "По таким товарам и дням часть выводов может быть неточной.", "actions": ["Откройте список непонятных операций", "Проверьте выплаты и удержания", "Не принимайте решение по этим товарам только по одному отчету"], "cta": {"label": "Показать непонятные операции", "route": "/dashboard"}},
            "negative_days_cluster_alert": {"what_happened": "В отдельные дни расходы оказались слишком высокими.", "why_it_matters": "Если это повторится, минус может закрепиться.", "actions": ["Откройте худшие дни", "Посмотрите, что именно выросло", "Сравните с обычным уровнем расходов"], "cta": {"label": "Показать убыточные дни", "route": "/dashboard"}},
            "sku_bleeding": {"what_happened": "Несколько товаров продаются, но почти не оставляют денег или уже дают минус.", "why_it_matters": "Такие товары могут тянуть вниз весь результат магазина.", "actions": ["Откройте список таких товаров", "Проверьте цену", "Проверьте себестоимость и рекламу"], "cta": {"label": "Показать проблемные товары", "route": "/unit-economics"}},
            "data_confidence_alert": {"what_happened": "Система видит не все детали по деньгам на уровне отдельных товаров.", "why_it_matters": "Некоторые выводы по товарам и дням могут быть неточными.", "actions": ["Смотрите выводы сначала на уровне магазина", "Дождитесь полной синхронизации", "Проверьте статус обновления данных"], "cta": {"label": "Проверить статус обновления", "route": "/settings"}},
        }
        selected = copy_map.get(rule_code)
        if selected:
            payload.setdefault("what_happened", selected["what_happened"])
            payload.setdefault("why_it_matters", selected["why_it_matters"])
            payload.setdefault("actions", selected["actions"])
            payload.setdefault("cta", selected["cta"])
        else:
            payload.setdefault("what_happened", str(event.get("summary") or event.get("message") or ""))
            payload.setdefault("why_it_matters", "Если ничего не делать, риск может усилиться.")
            payload.setdefault("actions", cast(List[str], payload.get("next_steps") or ["Откройте детали и проверьте причину"]))
        event["payload"] = payload
        return event

    @classmethod
    def _silent_profit_erosion(cls, user_id: int, sales: List[Any], rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        current_sales, baseline_sales = cls._split_current_and_baseline(sales, rule)
        if len(current_sales) < int(rule.get("sample_guard", 1)):
            return None
        kpis = cls._kpis(current_sales)
        revenue = float(kpis["revenue"])
        gross_profit = float(kpis["gross_profit"])
        if revenue <= 0 or gross_profit <= 0:
            return None
        margin_ratio = gross_profit / revenue
        baseline_margin = None
        if baseline_sales:
            baseline_kpis = cls._kpis(baseline_sales)
            baseline_revenue = float(baseline_kpis["revenue"])
            baseline_profit = float(baseline_kpis["gross_profit"])
            if baseline_revenue > 0 and baseline_profit > 0:
                baseline_margin = baseline_profit / baseline_revenue
        is_below_threshold, effective_threshold = cls._effective_threshold_below(margin_ratio, baseline_margin, rule)
        if not is_below_threshold:
            return None
        return {"rule_code": "silent_profit_erosion", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"Маржа сжалась до {margin_ratio:.1%}, хотя прибыль еще положительная.", "message": f"Seller-safety: запас по марже снизился до {margin_ratio:.1%}.", "fingerprint": cls._fingerprint("silent_profit_erosion", "seller", str(user_id), rule), "scope_type": "seller", "scope_key": str(user_id), "scope_label": f"user:{user_id}", "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "margin_ratio": f"{margin_ratio:.1%}", "baseline_margin_ratio": f"{baseline_margin:.1%}" if baseline_margin is not None else None, "threshold_mode": rule.get("threshold_mode", "static"), "effective_threshold": f"{effective_threshold:.1%}" if effective_threshold is not None else None, "next_steps": ["Проверьте слабые SKU", "Сравните расходы и рекламу", "Подготовьте корректировку цен"]}}

    @staticmethod
    def _should_emit(latest: Optional[NotificationLog], event: Dict[str, Any]) -> bool:
        if not latest:
            return True
        row = cast(Any, latest)
        if row.state == "recovered":
            return True
        cooldown_until = AlertService._as_utc(cast(Optional[datetime], row.cooldown_until))
        return cooldown_until is None or NotificationService._utcnow() >= cooldown_until

    @classmethod
    def _build_recoveries(cls, db: Session, user_id: int, safe_fingerprints: set[str]) -> List[Dict[str, Any]]:
        logs = db.query(NotificationLog).filter(NotificationLog.user_id == user_id, NotificationLog.rule_code.in_(list(cls.MANAGED_RULES))).order_by(NotificationLog.triggered_at.desc()).all()
        latest_by_fingerprint: Dict[str, Any] = {}
        for log in logs:
            row = cast(Any, log)
            if row.fingerprint and row.fingerprint not in latest_by_fingerprint:
                latest_by_fingerprint[row.fingerprint] = row
        recoveries = []
        now = NotificationService._utcnow()
        for fingerprint, row in latest_by_fingerprint.items():
            if row.state == "open" and fingerprint in safe_fingerprints:
                recoveries.append({"rule_code": row.rule_code or row.type, "severity": "info", "state": "recovered", "title": f"Восстановление: {row.title or row.rule_code}", "summary": f"Состояние по {row.scope_label or row.scope_key or 'объекту'} вернулось в безопасный диапазон.", "message": f"Seller-safety: инцидент {row.rule_code or row.type} восстановился.", "fingerprint": fingerprint, "scope_type": row.scope_type, "scope_key": row.scope_key, "scope_label": row.scope_label, "delivery_mode": "digest" if row.rule_code == "sku_bleeding" else "instant", "cooldown_until": now, "recovered_at": now, "payload": {"next_steps": ["Проверьте, что улучшение устойчиво"]}})
        return recoveries
    @staticmethod
    def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return None
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
