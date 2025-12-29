"""
Утилиты для работы с часовыми поясами
"""
from datetime import datetime
from zoneinfo import ZoneInfo

# Московский часовой пояс
APP_TIMEZONE = ZoneInfo("Europe/Moscow")


def app_now() -> datetime:
    """
    Возвращает текущее время в московском часовом поясе
    
    Returns:
        datetime: Текущее время в Europe/Moscow
    """
    return datetime.now(APP_TIMEZONE)
