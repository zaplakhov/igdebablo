"""
Module: notification_service
Role: Единая точка правды для seller-safety настроек, inbox-state и journal delivery
Source of Truth: backend/app/services/notification_service.py
Uses: app.models.notification:Notification:true, app.models.notification:NotificationLog:true, app.models.user:User:true, app.services.telegram_service:TelegramService:true
Used by: backend/app/api/notifications.py:get_notification_settings:true, backend/app/services/alert_service.py:AlertService.check_thresholds:true, backend/app/services/telegram_binding_service.py:TelegramService.bind_telegram:true
Glossary: ai/glossary/analytics.md
"""
from __future__ import annotations

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Optional, cast

from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.models.notification import Notification, NotificationLog
from app.models.user import User
from app.schemas.notification import (
    DigestSettings,
    NotificationActionResponse,
    NotificationCardCta,
    NotificationChannelStatus,
    NotificationCheckResult,
    NotificationLogResponse,
    NotificationRuleConfig,
    NotificationSettingsResponse,
    NotificationSettingsUpdate,
    NotificationTestResponse,
    NotificationUnreadSummaryResponse,
)
from app.services.telegram_service import TelegramService


NOTIFICATION_RUNTIME_UNAVAILABLE_DETAIL = (
    "Notification API временно недоступен: backend notification runtime не смог "
    "обработать запрос. Проверьте миграции и доступность базы данных."
)


class NotificationService:
    DEFAULT_SETTINGS: Dict[str, Any] = {"preset": "working_day", "critical_override": True, "quiet_hours": {"enabled": True, "start": "22:00", "end": "09:00", "timezone": "Europe/Moscow"}, "digest": {"enabled": True, "time": "09:00", "slots": ["09:00"], "timezone": "Europe/Moscow"}}
    DEFAULT_RULES: Dict[str, Dict[str, Any]] = {
        "critical_net_loss": {"title": "Вы начали терять деньги", "description": "За последние несколько дней расходы стали больше, чем прибыль.", "severity": "critical", "delivery_mode": "instant", "is_enabled": True, "threshold": 0.0, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 300.0, "cooldown_hours": 12, "lookback_days": 3, "sample_guard": 2, "scope_type": "seller"},
        "profit_drop": {"title": "Запас по прибыли почти закончился", "description": "Прибыль заметно просела и может быстро уйти в минус.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 250.0, "threshold_mode": "baseline_relative", "baseline_window_days": 14, "baseline_ratio": 0.6, "recovery_threshold": 600.0, "cooldown_hours": 24, "lookback_days": 3, "sample_guard": 2, "scope_type": "seller"},
        "ad_cost_overrun": {"title": "Реклама стала слишком дорогой", "description": "За привлечение покупателя вы платите заметно больше, чем раньше.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 0.25, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 0.18, "cooldown_hours": 24, "lookback_days": 3, "sample_guard": 2, "scope_type": "seller"},
        "expense_spike": {"title": "На продажи стало уходить слишком много денег", "description": "Комиссии, логистика или другие расходы выросли сильнее обычного.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 0.45, "threshold_mode": "baseline_relative", "baseline_window_days": 14, "baseline_ratio": 1.4, "recovery_threshold": 0.30, "cooldown_hours": 24, "lookback_days": 3, "sample_guard": 2, "scope_type": "seller"},
        "returns_spike": {"title": "Возвраты начали съедать прибыль", "description": "Покупатели стали чаще возвращать товар.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 0.20, "threshold_mode": "baseline_relative", "baseline_window_days": 21, "baseline_ratio": 1.5, "recovery_threshold": 0.12, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 3, "scope_type": "seller"},
        "sku_bleeding": {"title": "Нашли товары, которые мешают зарабатывать", "description": "Несколько товаров продаются, но почти не оставляют денег или уже дают минус.", "severity": "warning", "delivery_mode": "digest", "is_enabled": True, "threshold": -300.0, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 150.0, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 3, "scope_type": "seller"},
        "silent_profit_erosion": {"title": "Запас по прибыли почти закончился", "description": "Вы еще не в минусе, но после всех расходов остается слишком мало.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 0.08, "threshold_mode": "baseline_relative", "baseline_window_days": 21, "baseline_ratio": 0.75, "recovery_threshold": 0.15, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 3, "scope_type": "seller"},
        "thin_margin_alert": {"title": "Запас по прибыли почти закончился", "description": "Вы еще в плюсе, но запаса почти не осталось.", "severity": "critical", "delivery_mode": "instant", "is_enabled": True, "threshold": 0.05, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 0.10, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 4, "scope_type": "seller"},
        "payout_gap_alert": {"title": "Продажи есть, а денег приходит слишком мало", "description": "К выплате приходит заметно меньше денег, чем ожидается по продажам.", "severity": "critical", "delivery_mode": "instant", "is_enabled": True, "threshold": 0.55, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 0.75, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 4, "scope_type": "seller"},
        "unclassified_money_flow_alert": {"title": "Часть денег списывается неочевидно", "description": "Есть операции, по которым пока нельзя ясно показать источник списаний или выплат.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 0.20, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 0.10, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 8, "scope_type": "seller"},
        "cpc_spike_alert": {"title": "Реклама стала слишком дорогой", "description": "Стоимость привлечения покупателя резко выросла.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 1.5, "threshold_mode": "baseline_relative", "baseline_window_days": 21, "baseline_ratio": 1.35, "recovery_threshold": 1.1, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 6, "scope_type": "seller"},
        "negative_days_cluster_alert": {"title": "В последние дни были продажи в минус", "description": "В отдельные дни расходы оказались слишком высокими.", "severity": "warning", "delivery_mode": "business_hours", "is_enabled": True, "threshold": 2.0, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 1.0, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 5, "scope_type": "seller"},
        "data_confidence_alert": {"title": "Часть данных по выплатам пока неполная", "description": "По части операций не хватает данных для точных выводов.", "severity": "warning", "delivery_mode": "digest", "is_enabled": True, "threshold": 0.15, "threshold_mode": "static", "baseline_window_days": None, "baseline_ratio": None, "recovery_threshold": 0.08, "cooldown_hours": 24, "lookback_days": 7, "sample_guard": 10, "scope_type": "seller"},
    }

    @staticmethod
    def _utcnow() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)

    @classmethod
    def _build_rules_from_legacy(cls, thresholds: Optional[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        rules = {key: value.copy() for key, value in cls.DEFAULT_RULES.items()}
        legacy = thresholds or {}
        if "alert_on_loss" in legacy:
            rules["critical_net_loss"]["is_enabled"] = bool(legacy["alert_on_loss"])
        if "min_margin" in legacy:
            rules["ad_cost_overrun"]["threshold"] = min(max(float(legacy["min_margin"]) / 100, 0.1), 0.6)
        return rules

    @classmethod
    def ensure_user_settings(cls, db: Session, user_id: int) -> Notification:
        settings = cast(Any, db.query(Notification).filter(Notification.user_id == user_id).first())
        if settings is None:
            settings = Notification(user_id=user_id, thresholds_json={"legacy_source": "auto_default"}, settings_json=cls.DEFAULT_SETTINGS.copy(), rules_json=cls._build_rules_from_legacy(None), is_active=True)
            db.add(settings)
            db.commit()
            db.refresh(settings)
            return cast(Notification, settings)
        changed = False
        if settings.settings_json is None:
            settings.settings_json = cls.DEFAULT_SETTINGS.copy()
            changed = True
        if settings.rules_json is None:
            settings.rules_json = cls._build_rules_from_legacy(cast(Optional[Dict[str, Any]], settings.thresholds_json))
            changed = True
        if changed:
            db.commit()
            db.refresh(settings)
        return cast(Notification, settings)

    @classmethod
    def get_rule_map(cls, notification: Notification) -> Dict[str, Dict[str, Any]]:
        row = cast(Any, notification)
        rules = cast(Optional[Dict[str, Any]], row.rules_json) or cls._build_rules_from_legacy(cast(Optional[Dict[str, Any]], row.thresholds_json))
        merged = {key: value.copy() for key, value in cls.DEFAULT_RULES.items()}
        for code, payload in rules.items():
            if code in merged and isinstance(payload, dict):
                merged[code].update(payload)
        return merged

    @classmethod
    def _summary(cls, rules: Dict[str, Dict[str, Any]], settings: Dict[str, Any]) -> Dict[str, Any]:
        enabled = {code: rule for code, rule in rules.items() if rule.get("is_enabled", True)}
        digest = cls._normalize_digest_settings(cast(Optional[Dict[str, Any]], settings.get("digest")))
        return {"enabled_rules": sorted(enabled), "instant_rules": sorted(code for code, rule in enabled.items() if rule.get("delivery_mode") == "instant"), "business_hours_rules": sorted(code for code, rule in enabled.items() if rule.get("delivery_mode") == "business_hours"), "digest_rules": sorted(code for code, rule in enabled.items() if rule.get("delivery_mode") == "digest"), "quiet_hours": settings.get("quiet_hours", {}), "digest": digest}

    @classmethod
    def _normalize_digest_settings(cls, digest: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        raw = (digest or {}).copy()
        slots = raw.get("slots")
        if not isinstance(slots, list):
            slots = [raw.get("time") or cls.DEFAULT_SETTINGS["digest"]["time"]]

        normalized_slots: List[str] = []
        for item in slots:
            value = str(item or "").strip()
            try:
                cls._parse_hhmm(value, cls.DEFAULT_SETTINGS["digest"]["time"])
            except Exception:
                continue
            if value and value not in normalized_slots:
                normalized_slots.append(value)

        if not normalized_slots:
            normalized_slots = [cls.DEFAULT_SETTINGS["digest"]["time"]]

        normalized_slots = normalized_slots[:2]
        return {
            "enabled": bool(raw.get("enabled", True)),
            "time": normalized_slots[0],
            "slots": normalized_slots,
            "timezone": str(raw.get("timezone") or cls.DEFAULT_SETTINGS["digest"]["timezone"]),
        }

    @staticmethod
    def _normalize_preset(value: Optional[str]) -> str:
        aliases = {None: "working_day", "standard": "working_day", "always_on": "always_on", "working_day": "working_day", "critical_only": "critical_only", "digest_only": "digest_only"}
        return aliases.get(value, "working_day")

    @classmethod
    def get_settings_snapshot(cls, db: Session, user: User) -> NotificationSettingsResponse:
        user_row = cast(Any, user)
        settings = cast(Any, cls.ensure_user_settings(db, cast(int, user_row.id)))
        raw = cls.DEFAULT_SETTINGS.copy()
        raw.update(cast(Optional[Dict[str, Any]], settings.settings_json) or {})
        raw["preset"] = cls._normalize_preset(cast(Optional[str], raw.get("preset")))
        raw["digest"] = cls._normalize_digest_settings(cast(Optional[Dict[str, Any]], raw.get("digest")))
        rules = cls.get_rule_map(settings)
        response_rules = [NotificationRuleConfig(rule_code=code, **payload) for code, payload in rules.items()]
        return NotificationSettingsResponse(id=cast(int, settings.id), is_active=bool(settings.is_active), preset=raw["preset"], critical_override=bool(raw["critical_override"]), quiet_hours=raw["quiet_hours"], digest=DigestSettings(**raw["digest"]), channel=NotificationChannelStatus(telegram_connected=bool(user_row.telegram_connected), telegram_target=cast(Optional[str], user_row.telegram_id)), rules=response_rules, summary=cls._summary(rules, raw), last_check_at=cast(Optional[datetime], settings.last_check_at), last_test_at=cast(Optional[datetime], settings.last_test_at), last_digest_at=cast(Optional[datetime], settings.last_digest_at))

    @classmethod
    def update_settings(cls, db: Session, user: User, settings_update: NotificationSettingsUpdate) -> NotificationSettingsResponse:
        settings = cast(Any, cls.ensure_user_settings(db, cast(int, cast(Any, user).id)))
        raw = cls.DEFAULT_SETTINGS.copy()
        raw.update(cast(Optional[Dict[str, Any]], settings.settings_json) or {})
        raw["preset"] = cls._normalize_preset(cast(Optional[str], raw.get("preset")))
        raw["digest"] = cls._normalize_digest_settings(cast(Optional[Dict[str, Any]], raw.get("digest")))
        rules = cls.get_rule_map(settings)
        payload = settings_update.model_dump(exclude_unset=True)
        if "is_active" in payload:
            settings.is_active = bool(payload["is_active"])
        for key in ("preset", "critical_override", "quiet_hours", "digest"):
            if key in payload:
                raw[key] = payload[key]
        raw["preset"] = cls._normalize_preset(cast(Optional[str], raw.get("preset")))
        raw["digest"] = cls._normalize_digest_settings(cast(Optional[Dict[str, Any]], raw.get("digest")))
        for rule_code, patch in payload.get("rules", {}).items():
            if rule_code in rules:
                rules[rule_code].update({k: v for k, v in patch.items() if v is not None})
        settings.settings_json = raw
        settings.rules_json = rules
        db.commit()
        db.refresh(settings)
        return cls.get_settings_snapshot(db, user)

    @classmethod
    def _visible_query(cls, db: Session, user_id: int):
        return db.query(NotificationLog).filter(
            NotificationLog.user_id == user_id,
            NotificationLog.cleared_at.is_(None),
            or_(NotificationLog.rule_code.is_(None), NotificationLog.rule_code != "daily_digest"),
            NotificationLog.type != "daily_digest",
        )

    @classmethod
    def serialize_log(cls, log: NotificationLog) -> NotificationLogResponse:
        row = cast(Any, log)
        channels = cast(Optional[Dict[str, Any]], row.channels_json) or {}
        payload = cast(Optional[Dict[str, Any]], row.payload_json) or {}
        cta_payload = cast(Optional[Dict[str, Any]], payload.get("cta")) if isinstance(payload, dict) else None
        triggered_at = cast(datetime, row.triggered_at)
        return NotificationLogResponse(
            id=cast(int, row.id),
            rule_code=cast(str, row.rule_code or row.type),
            severity=cast(str, row.severity),
            state=cast(str, row.state),
            title=cast(str, row.title or row.rule_code or row.type),
            summary=cast(str, row.summary or row.message),
            message=cast(str, row.message),
            fingerprint=cast(Optional[str], row.fingerprint),
            scope_type=cast(Optional[str], row.scope_type),
            scope_key=cast(Optional[str], row.scope_key),
            scope_label=cast(Optional[str], row.scope_label),
            delivery_mode=cast(str, row.delivery_mode),
            channels=channels,
            payload=payload,
            what_happened=cast(str, payload.get("what_happened") or row.summary or row.message),
            why_it_matters=cast(str, payload.get("why_it_matters") or ""),
            actions=[str(item) for item in cast(List[Any], payload.get("actions") or payload.get("next_steps") or [])][:3],
            cta=NotificationCardCta(**cta_payload) if isinstance(cta_payload, dict) and cta_payload.get("label") and cta_payload.get("route") else None,
            repeat_count=int(row.repeat_count or 0),
            triggered_at=triggered_at,
            read_at=cast(Optional[datetime], row.read_at),
            cleared_at=cast(Optional[datetime], row.cleared_at),
            recovered_at=cast(Optional[datetime], row.recovered_at),
        )

    @classmethod
    def get_history(cls, db: Session, user_id: int, limit: int = 50) -> List[NotificationLogResponse]:
        logs = cls._visible_query(db, user_id).order_by(NotificationLog.triggered_at.desc()).limit(limit).all()
        return [cls.serialize_log(cast(NotificationLog, log)) for log in logs]

    @classmethod
    def get_unread_summary(cls, db: Session, user_id: int) -> NotificationUnreadSummaryResponse:
        logs = cls._visible_query(db, user_id).filter(NotificationLog.read_at.is_(None)).all()
        rows = [cast(Any, log) for log in logs]
        def channel_status(row: Any) -> str:
            channels = cast(Optional[Dict[str, Any]], row.channels_json) or {}
            telegram = cast(Optional[Dict[str, Any]], channels.get("telegram")) if isinstance(channels, dict) else None
            return cast(str, (telegram or {}).get("status", ""))

        return NotificationUnreadSummaryResponse(
            unread_total=len(rows),
            unread_critical=sum(1 for row in rows if row.severity == "critical"),
            unread_warning=sum(1 for row in rows if row.severity == "warning"),
            unread_info=sum(1 for row in rows if row.severity not in {"critical", "warning"}),
            unread_new=sum(1 for row in rows if row.state == "open" and int(row.repeat_count or 0) == 0),
            unread_active=sum(1 for row in rows if row.state == "open" and int(row.repeat_count or 0) > 0),
            unread_recovered=sum(1 for row in rows if row.state == "recovered"),
            unread_digest=sum(1 for row in rows if row.state == "digest" or channel_status(row) == "sent_via_digest"),
            unread_delivery_failed=sum(1 for row in rows if channel_status(row).startswith("failed")),
            latest_event_at=max((cast(datetime, row.triggered_at) for row in rows), default=None),
        )

    @classmethod
    def _bulk_update(cls, db: Session, user_id: int, clear: bool, ids: Optional[List[int]] = None) -> NotificationActionResponse:
        logs = cls._visible_query(db, user_id)
        if ids:
            logs = logs.filter(NotificationLog.id.in_(ids))
        if not clear:
            logs = logs.filter(NotificationLog.read_at.is_(None))
        rows = [cast(Any, log) for log in logs.all()]
        now = cls._utcnow()
        for row in rows:
            row.read_at = row.read_at or now
            if clear:
                row.cleared_at = now
        db.commit()
        return NotificationActionResponse(affected=len(rows), unread_summary=cls.get_unread_summary(db, user_id))

    @classmethod
    def mark_all_read(cls, db: Session, user_id: int) -> NotificationActionResponse:
        return cls._bulk_update(db, user_id, clear=False)

    @classmethod
    def mark_selected_read(cls, db: Session, user_id: int, ids: Optional[List[int]] = None, mark_all: bool = False) -> NotificationActionResponse:
        return cls._bulk_update(db, user_id, clear=False, ids=None if mark_all else ids)

    @classmethod
    def clear_history(cls, db: Session, user_id: int) -> NotificationActionResponse:
        return cls.clear_history_view(db, user_id, clear_all=True)

    @classmethod
    def clear_history_view(cls, db: Session, user_id: int, ids: Optional[List[int]] = None, clear_all: bool = False) -> NotificationActionResponse:
        return cls._bulk_update(db, user_id, clear=True, ids=None if clear_all else ids)

    @classmethod
    def get_latest_log(cls, db: Session, user_id: int, fingerprint: str) -> Optional[NotificationLog]:
        return cast(Optional[NotificationLog], db.query(NotificationLog).filter(NotificationLog.user_id == user_id, NotificationLog.fingerprint == fingerprint).order_by(NotificationLog.triggered_at.desc(), NotificationLog.id.desc()).first())

    @staticmethod
    def _parse_hhmm(value: str, fallback: str) -> time:
        source = value or fallback
        hour, minute = source.split(":", 1)
        return time(hour=int(hour), minute=int(minute))

    @classmethod
    def _resolve_timezone(cls, timezone_name: Optional[str]) -> timezone | ZoneInfo:
        if not timezone_name:
            return timezone.utc
        try:
            return ZoneInfo(timezone_name)
        except Exception:
            return timezone.utc

    @classmethod
    def _within_business_hours(cls, quiet_hours: Dict[str, Any]) -> bool:
        if not quiet_hours.get("enabled", True):
            return True
        tz = cls._resolve_timezone(cast(Optional[str], quiet_hours.get("timezone")))
        current_time = datetime.now(tz).time()
        start = cls._parse_hhmm(cast(str, quiet_hours.get("start", "22:00")), "22:00")
        end = cls._parse_hhmm(cast(str, quiet_hours.get("end", "09:00")), "09:00")
        if start == end:
            return False
        if start < end:
            return not (start <= current_time < end)
        return end <= current_time < start

    @classmethod
    def _is_digest_due(cls, settings_payload: Dict[str, Any], last_digest_at: Optional[datetime]) -> bool:
        digest = cls._normalize_digest_settings(cast(Optional[Dict[str, Any]], settings_payload.get("digest")))
        if not digest.get("enabled", True):
            return False
        tz = cls._resolve_timezone(cast(Optional[str], digest.get("timezone")))
        now_local = datetime.now(tz)
        if last_digest_at is None:
            return any(now_local >= datetime.combine(now_local.date(), cls._parse_hhmm(slot, "09:00"), tzinfo=tz) for slot in digest.get("slots", []))
        last_local = cls._as_utc(last_digest_at).astimezone(tz)
        for slot in digest.get("slots", []):
            scheduled_at = datetime.combine(now_local.date(), cls._parse_hhmm(slot, "09:00"), tzinfo=tz)
            if now_local >= scheduled_at and last_local < scheduled_at:
                return True
        return False

    @classmethod
    def _route(cls, settings: Dict[str, Any], event: Dict[str, Any]) -> str:
        if event["severity"] == "critical" and settings.get("critical_override", True):
            return "instant"
        if event["delivery_mode"] == "instant":
            return "instant"
        if event["delivery_mode"] == "business_hours" and cls._within_business_hours(settings.get("quiet_hours", {})):
            return "instant"
        if event["delivery_mode"] == "business_hours":
            return "deferred_business_hours"
        return "deferred_digest"

    @classmethod
    async def deliver_event(cls, db: Session, user: User, event: Dict[str, Any], telegram_service: Optional[TelegramService] = None, force_telegram: bool = False) -> NotificationCheckResult:
        user_row = cast(Any, user)
        settings = cast(Any, cls.ensure_user_settings(db, cast(int, user_row.id)))
        now, service = cls._utcnow(), telegram_service or TelegramService()
        route = "instant" if force_telegram else cls._route(cast(Optional[Dict[str, Any]], settings.settings_json) or cls.DEFAULT_SETTINGS.copy(), event)
        target = cast(Optional[str], user_row.telegram_id)
        deferred_status = "deferred_business_hours" if route == "deferred_business_hours" else "deferred_digest"
        log = NotificationLog(user_id=cast(int, user_row.id), type=event["rule_code"], rule_code=event["rule_code"], severity=event["severity"], state=event["state"], title=event["title"], message=event["message"], summary=event["summary"], fingerprint=event["fingerprint"], scope_type=event.get("scope_type"), scope_key=event.get("scope_key"), scope_label=event.get("scope_label"), delivery_mode=event["delivery_mode"], payload_json=event.get("payload", {}), channels_json={"telegram": {"status": deferred_status if route != "instant" else "pending", "target": target}}, repeat_count=int(event.get("repeat_count", 0)), triggered_at=now, sent_at=now, cooldown_until=event.get("cooldown_until"), recovered_at=event.get("recovered_at"))
        db.add(log)
        db.flush()
        log_row = cast(Any, log)
        telegram_status = "deferred"
        if route == "instant" and target:
            sent = await service.send_event(target, event)
            telegram_status = "sent" if sent else "failed"
            log_row.channels_json = {"telegram": {"status": telegram_status, "target": target}}
            if sent:
                log_row.telegram_sent_at = now
        elif not target:
            telegram_status = "unbound"
            log_row.channels_json = {"telegram": {"status": telegram_status, "target": None}}
        db.commit()
        db.refresh(log)
        row = cast(Any, log)
        return NotificationCheckResult(rule_code=cast(str, row.rule_code or row.type), fingerprint=cast(str, row.fingerprint or ""), severity=cast(str, row.severity), state=cast(str, row.state), delivery_mode=cast(str, row.delivery_mode), summary=cast(str, row.summary or row.message), telegram_status=telegram_status)

    @classmethod
    async def flush_pending_business_hours(cls, db: Session, user: User, telegram_service: Optional[TelegramService] = None) -> int:
        user_row = cast(Any, user)
        settings = cast(Any, cls.ensure_user_settings(db, cast(int, user_row.id)))
        settings_payload = cast(Optional[Dict[str, Any]], settings.settings_json) or cls.DEFAULT_SETTINGS.copy()
        if not cls._within_business_hours(cast(Dict[str, Any], settings_payload.get("quiet_hours", {}))):
            return 0

        target = cast(Optional[str], user_row.telegram_id)
        if not target:
            return 0

        service = telegram_service or TelegramService()
        logs = db.query(NotificationLog).filter(
            NotificationLog.user_id == user_row.id,
            NotificationLog.telegram_sent_at.is_(None),
            NotificationLog.delivery_mode == "business_hours",
        ).order_by(NotificationLog.triggered_at.asc()).all()

        sent_count = 0
        now = cls._utcnow()
        for log in logs:
            row = cast(Any, log)
            channels = cast(Optional[Dict[str, Any]], row.channels_json) or {}
            telegram = cast(Optional[Dict[str, Any]], channels.get("telegram")) if isinstance(channels, dict) else None
            status = cast(str, (telegram or {}).get("status", ""))
            if status not in {"deferred_business_hours", "failed_business_hours"}:
                continue

            event = {
                "rule_code": row.rule_code or row.type,
                "severity": row.severity,
                "state": row.state,
                "title": row.title,
                "summary": row.summary or row.message,
                "message": row.message,
                "fingerprint": row.fingerprint,
                "scope_type": row.scope_type,
                "scope_key": row.scope_key,
                "scope_label": row.scope_label,
                "delivery_mode": row.delivery_mode,
                "payload": row.payload_json or {},
            }
            sent = await service.send_event(target, event)
            if sent:
                row.telegram_sent_at = now
                row.channels_json = {"telegram": {"status": "sent", "target": target}}
                sent_count += 1
            else:
                row.channels_json = {"telegram": {"status": "failed_business_hours", "target": target}}

        if sent_count or logs:
            db.commit()
        return sent_count

    @classmethod
    async def send_test_notification(cls, db: Session, user: User) -> NotificationTestResponse:
        user_row = cast(Any, user)
        event = {"rule_code": "test_notification", "severity": "info", "state": "test", "title": "Тест seller-safety канала", "summary": "Тестовое уведомление по текущим seller-safety настройкам.", "message": "Тестовое seller-safety уведомление. Проверьте Telegram и on-site inbox.", "fingerprint": f"test:{user_row.id}", "scope_type": "seller", "scope_key": str(user_row.id), "scope_label": cast(str, user_row.email), "delivery_mode": "instant", "payload": {"kind": "test"}}
        result = await cls.deliver_event(db, user, event, force_telegram=True)
        settings = cast(Any, cls.ensure_user_settings(db, cast(int, user_row.id)))
        settings.last_test_at = cls._utcnow()
        db.commit()
        log = cls.get_latest_log(db, cast(int, user_row.id), event["fingerprint"])
        return NotificationTestResponse(ok=result.telegram_status == "sent", delivery_status=result.telegram_status, log_id=cast(int, cast(Any, log).id) if log else 0, message="Тестовое уведомление обработано")

    @classmethod
    async def send_pending_digest(cls, db: Session, user: User, ignore_schedule: bool = True) -> Optional[NotificationCheckResult]:
        user_row = cast(Any, user)
        settings = cast(Any, cls.ensure_user_settings(db, cast(int, user_row.id)))
        settings_payload = cast(Optional[Dict[str, Any]], settings.settings_json) or cls.DEFAULT_SETTINGS.copy()
        digest = cls._normalize_digest_settings(cast(Optional[Dict[str, Any]], settings_payload.get("digest")))
        if not bool(settings.is_active) or not digest.get("enabled", True):
            return None
        if not ignore_schedule and not cls._is_digest_due(settings_payload, cast(Optional[datetime], settings.last_digest_at)):
            return None
        logs = db.query(NotificationLog).filter(NotificationLog.user_id == user_row.id, NotificationLog.telegram_sent_at.is_(None), NotificationLog.delivery_mode == "digest", NotificationLog.state.in_(["open", "recovered"])).order_by(NotificationLog.triggered_at.asc()).all()
        pending = [cast(NotificationLog, log) for log in logs]
        if not pending:
            return None
        event = {
            "rule_code": "daily_digest",
            "severity": "info",
            "state": "digest",
            "title": "Сводка seller-safety за день",
            "summary": f"Собрали {len(pending)} сигналов в один отчет.",
            "message": f"Собрали {len(pending)} сигналов в один отчет.",
            "fingerprint": f"daily_digest:{user_row.id}:{datetime.now().date().isoformat()}",
            "scope_type": "seller",
            "scope_key": str(user_row.id),
            "scope_label": cast(str, user_row.email),
            "delivery_mode": "instant",
            "payload": {"kind": "digest", "items": [cls.serialize_log(log).model_dump(mode="json") for log in pending]},
        }
        now = cls._utcnow()
        service = TelegramService()
        sent = bool(user_row.telegram_id) and await service.send_event(cast(str, user_row.telegram_id), event)
        result = NotificationCheckResult(
            rule_code="daily_digest",
            fingerprint=event["fingerprint"],
            severity="info",
            state="digest",
            delivery_mode="instant",
            summary=event["summary"],
            telegram_status="sent" if sent else ("unbound" if not user_row.telegram_id else "failed"),
        )
        for log in pending:
            row = cast(Any, log)
            if sent and user_row.telegram_id:
                row.telegram_sent_at = now
                row.channels_json = {"telegram": {"status": "sent_via_digest", "target": user_row.telegram_id}}
            elif not user_row.telegram_id:
                row.channels_json = {"telegram": {"status": "unbound_digest", "target": None}}
            else:
                row.channels_json = {"telegram": {"status": "failed_digest", "target": user_row.telegram_id}}
        if sent:
            settings.last_digest_at = now
        db.commit()
        return result
