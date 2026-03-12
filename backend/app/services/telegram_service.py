"""
Module: telegram_service
Role: Telegram delivery и шаблоны seller-safety сообщений
Source of Truth: backend/app/services/telegram_service.py
Uses: app.config:settings:true, telegram:Bot:true
Used by: backend/app/services/notification_service.py:NotificationService.deliver_event:true, backend/app/services/alert_service.py:AlertService.check_thresholds:true
Glossary: ai/glossary/analytics.md
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from telegram import Bot
from telegram.error import TelegramError

from app.config import settings

logger = logging.getLogger(__name__)


class TelegramService:
    """Сервис отправки seller-safety уведомлений в Telegram."""

    def __init__(self):
        self.bot = Bot(token=settings.TELEGRAM_BOT_TOKEN) if settings.TELEGRAM_BOT_TOKEN else None
        if not self.bot:
            logger.warning("TELEGRAM_BOT_TOKEN не установлен")

    async def send_message(self, chat_id: str, message: str, parse_mode: Optional[str] = "HTML") -> bool:
        if not self.bot:
            return False
        try:
            await self.bot.send_message(chat_id=chat_id, text=message, parse_mode=parse_mode)
            return True
        except TelegramError as exc:
            logger.error("Ошибка отправки сообщения в Telegram: %s", exc)
            return False

    def _format_metrics(self, payload: Dict[str, Any]) -> str:
        items = []
        for key in ("period", "gross_profit", "revenue", "advertising_ratio", "sku", "sample_count", "next_steps"):
            value = payload.get(key)
            if value in (None, "", []):
                continue
            if key == "next_steps":
                items.append("Что проверить: " + "; ".join(value))
            else:
                items.append(f"{key}: {value}")
        return "\n".join(items)

    def render_event(self, event: Dict[str, Any]) -> str:
        severity = event.get("severity", "info")
        payload = event.get("payload", {})
        title = event.get("title", event.get("rule_code", "Уведомление"))
        summary = event.get("summary", event.get("message", ""))
        details = self._format_metrics(payload)
        templates = {
            "critical": f"🚨 <b>{title}</b>\n\n{summary}",
            "warning": f"⚠️ <b>{title}</b>\n\n{summary}",
            "recovered": f"✅ <b>{title}</b>\n\n{summary}",
            "digest": f"🧾 <b>{title}</b>\n\n{summary}",
            "test": f"🧪 <b>{title}</b>\n\n{summary}",
            "info": f"ℹ️ <b>{title}</b>\n\n{summary}",
        }
        base = templates[severity if severity in templates else "info"]
        if event.get("state") == "recovered":
            base = templates["recovered"]
        if event.get("state") == "digest":
            base = templates["digest"]
        if event.get("state") == "test":
            base = templates["test"]
        return base if not details else f"{base}\n\n{details}"

    async def send_event(self, chat_id: str, event: Dict[str, Any]) -> bool:
        return await self.send_message(chat_id, self.render_event(event))
