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
            latest = NotificationService.get_latest_log(db, user_id, event["fingerprint"])
            if cls._should_emit(latest, event):
                if latest and cast(Any, latest).state == "open":
                    event["repeat_count"] = int(cast(Any, latest).repeat_count or 0) + 1
                result = await NotificationService.deliver_event(db, user, event, telegram_service=telegram_service)
                results.append(result.model_dump())
        for recovery in cls._build_recoveries(db, user_id, evaluations["safe"]):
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
            groups[str(getattr(row, "sku", None) or getattr(row, "nm_id", "unknown"))].append(row)
        active, safe = [], set()
        for sku, items in groups.items():
            if len(items) < int(rule.get("sample_guard", 1)):
                continue
            total_profit = sum(float(getattr(item, "profit", 0) or 0) for item in items)
            avg_roi = sum(float(getattr(item, "roi", 0) or 0) for item in items) / len(items)
            fingerprint = cls._fingerprint("sku_bleeding", "sku", sku, rule)
            if total_profit <= float(rule.get("threshold", -300)) or avg_roi <= 0:
                active.append({"rule_code": "sku_bleeding", "severity": rule["severity"], "state": "open", "title": rule["title"], "summary": f"SKU {sku} дал {total_profit:.2f} прибыли и ROI {avg_roi:.1f}%.", "message": f"Seller-safety: SKU {sku} стабильно теряет деньги.", "fingerprint": fingerprint, "scope_type": "sku", "scope_key": sku, "scope_label": sku, "delivery_mode": rule["delivery_mode"], "cooldown_until": NotificationService._utcnow() + timedelta(hours=int(rule["cooldown_hours"])), "payload": {"period": f"{rule['lookback_days']}d", "sku": sku, "gross_profit": round(total_profit, 2), "sample_count": len(items), "next_steps": ["Проверьте цену SKU", "Сверьте себестоимость", "Оцените рекламный трафик по SKU"]}})
            elif total_profit >= float(rule.get("recovery_threshold", 0)):
                safe.add(fingerprint)
        return {"active": active, "safe": safe}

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
