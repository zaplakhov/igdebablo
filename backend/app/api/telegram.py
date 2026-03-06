"""
API роуты для работы с Telegram
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_active_user
from app.services.telegram_binding_service import TelegramService

router = APIRouter()


@router.post("/generate-binding-code")
async def generate_binding_code(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Генерация уникального кода для привязки Telegram аккаунта
    Код действителен 5 минут
    """
    return TelegramService.generate_binding_code(db, current_user.id)


@router.post("/bind-telegram")
async def bind_telegram(
    code: str,
    telegram_id: str,
    db: Session = Depends(get_db),
):
    """
    Привязка Telegram ID к пользователю по коду
    Вызывается ботом после получения кода от пользователя
    """
    return TelegramService.bind_telegram(db, code, telegram_id)


@router.get("/check-binding-code/{code}")
async def check_binding_code(
    code: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Проверка статуса кода привязки (для фронтенда)
    """
    return TelegramService.check_binding_code(db, code, current_user.id)

