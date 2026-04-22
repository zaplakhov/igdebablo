"""
Module: notification_schemas
Role: Pydantic-контракт seller-safety настроек, истории и inbox-операций
Source of Truth: backend/app/schemas/notification.py

Uses:
  pydantic:BaseModel: true
  pydantic:Field: true

Used by:
  backend/app/api/notifications.py:get_notification_settings: true
  backend/app/services/notification_service.py:NotificationService.get_settings_snapshot: true

Glossary: ai/glossary/analytics.md
"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class QuietHoursSettings(BaseModel):
    enabled: bool = True
    start: str = "22:00"
    end: str = "09:00"
    timezone: str = "Europe/Moscow"


class DigestSettings(BaseModel):
    enabled: bool = True
    time: str = "09:00"
    slots: List[str] = Field(default_factory=lambda: ["09:00"])
    timezone: str = "Europe/Moscow"


class NotificationRuleConfig(BaseModel):
    rule_code: str
    title: str
    description: str
    severity: str
    delivery_mode: str
    is_enabled: bool = True
    threshold: Optional[float] = None
    threshold_mode: str = "static"
    baseline_window_days: Optional[int] = None
    baseline_ratio: Optional[float] = None
    recovery_threshold: Optional[float] = None
    cooldown_hours: int = 24
    lookback_days: int = 3
    sample_guard: int = 1
    scope_type: str = "seller"


class NotificationRulePatch(BaseModel):
    is_enabled: Optional[bool] = None
    delivery_mode: Optional[str] = None
    threshold: Optional[float] = None
    threshold_mode: Optional[str] = None
    baseline_window_days: Optional[int] = None
    baseline_ratio: Optional[float] = None
    recovery_threshold: Optional[float] = None
    cooldown_hours: Optional[int] = None
    lookback_days: Optional[int] = None
    sample_guard: Optional[int] = None


class NotificationSettingsUpdate(BaseModel):
    is_active: Optional[bool] = None
    preset: Optional[str] = None
    critical_override: Optional[bool] = None
    quiet_hours: Optional[QuietHoursSettings] = None
    digest: Optional[DigestSettings] = None
    rules: Optional[Dict[str, NotificationRulePatch]] = None


class NotificationChannelStatus(BaseModel):
    telegram_connected: bool
    telegram_target: Optional[str] = None
    delivery_source: str = "user.telegram_id"


class NotificationSettingsResponse(BaseModel):
    id: int
    is_active: bool
    preset: str
    critical_override: bool
    quiet_hours: QuietHoursSettings
    digest: DigestSettings
    channel: NotificationChannelStatus
    rules: List[NotificationRuleConfig]
    summary: Dict[str, Any] = Field(default_factory=dict)
    last_check_at: Optional[datetime] = None
    last_test_at: Optional[datetime] = None
    last_digest_at: Optional[datetime] = None


class NotificationCardCta(BaseModel):
    label: str
    route: str


class NotificationLogResponse(BaseModel):
    id: int
    rule_code: str
    severity: str
    state: str
    title: str
    summary: str
    message: str
    fingerprint: Optional[str] = None
    scope_type: Optional[str] = None
    scope_key: Optional[str] = None
    scope_label: Optional[str] = None
    delivery_mode: str
    channels: Dict[str, Any] = Field(default_factory=dict)
    payload: Dict[str, Any] = Field(default_factory=dict)
    what_happened: str = ""
    why_it_matters: str = ""
    actions: List[str] = Field(default_factory=list)
    cta: Optional[NotificationCardCta] = None
    repeat_count: int = 0
    triggered_at: datetime
    read_at: Optional[datetime] = None
    cleared_at: Optional[datetime] = None
    recovered_at: Optional[datetime] = None


class NotificationUnreadSummaryResponse(BaseModel):
    unread_total: int
    unread_critical: int
    unread_warning: int
    unread_info: int
    unread_new: int = 0
    unread_active: int = 0
    unread_recovered: int = 0
    unread_digest: int = 0
    unread_delivery_failed: int = 0
    latest_event_at: Optional[datetime] = None


class NotificationActionResponse(BaseModel):
    affected: int
    unread_summary: NotificationUnreadSummaryResponse


class NotificationBulkActionRequest(BaseModel):
    ids: Optional[List[int]] = None
    all: bool = False


class NotificationTestResponse(BaseModel):
    ok: bool
    delivery_status: str
    log_id: int
    message: str


class NotificationCheckResult(BaseModel):
    rule_code: str
    fingerprint: str
    severity: str
    state: str
    delivery_mode: str
    summary: str
    telegram_status: str


class NotificationCheckResponse(BaseModel):
    checked: bool
    alerts_sent: int
    results: List[NotificationCheckResult]
