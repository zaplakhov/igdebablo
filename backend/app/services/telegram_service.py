"""
Сервис для работы с Telegram ботом
"""
from telegram import Bot
from telegram.error import TelegramError
from typing import Optional
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class TelegramService:
    """Сервис для отправки уведомлений в Telegram"""

    def __init__(self):
        """Инициализация Telegram бота"""
        if settings.TELEGRAM_BOT_TOKEN:
            self.bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
        else:
            self.bot = None
            logger.warning("TELEGRAM_BOT_TOKEN не установлен")

    async def send_message(
        self,
        chat_id: str,
        message: str,
        parse_mode: Optional[str] = "HTML"
    ) -> bool:
        """
        Отправка сообщения в Telegram
        
        Args:
            chat_id: ID чата в Telegram
            message: Текст сообщения
            parse_mode: Режим парсинга (HTML, Markdown)
            
        Returns:
            True если сообщение отправлено успешно
        """
        if not self.bot:
            logger.error("Telegram бот не инициализирован")
            return False

        try:
            await self.bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode=parse_mode
            )
            return True
        except TelegramError as e:
            logger.error(f"Ошибка отправки сообщения в Telegram: {e}")
            return False

    async def send_alert(
        self,
        chat_id: str,
        alert_type: str,
        data: dict
    ) -> bool:
        """
        Отправка алерта о критичных значениях
        
        Args:
            chat_id: ID чата
            alert_type: Тип алерта (loss, low_roi, low_margin)
            data: Данные для алерта
            
        Returns:
            True если сообщение отправлено
        """
        messages = {
            "loss": f"⚠️ <b>Торговля в убыток!</b>\n\n"
                   f"SKU: {data.get('sku', 'N/A')}\n"
                   f"Прибыль: {data.get('profit', 0):.2f}₽\n"
                   f"Цена: {data.get('price', 0):.2f}₽\n"
                   f"Себестоимость: {data.get('cost_price', 0):.2f}₽",
            
            "low_roi": f"📉 <b>Низкий ROI!</b>\n\n"
                      f"SKU: {data.get('sku', 'N/A')}\n"
                      f"ROI: {data.get('roi', 0):.1f}%\n"
                      f"Порог: {data.get('threshold', 0):.1f}%\n"
                      f"Прибыль: {data.get('profit', 0):.2f}₽",
            
            "low_margin": f"📊 <b>Низкая маржа!</b>\n\n"
                         f"Категория: {data.get('category', 'N/A')}\n"
                         f"Маржа: {data.get('margin', 0):.1f}%\n"
                         f"Порог: {data.get('threshold', 0):.1f}%\n"
                         f"Средний ROI: {data.get('avg_roi', 0):.1f}%",
        }

        message = messages.get(alert_type, f"Алерт: {alert_type}\n{data}")
        return await self.send_message(chat_id, message)

