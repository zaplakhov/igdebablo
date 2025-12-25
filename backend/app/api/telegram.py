"""
API роуты для работы с Telegram
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.telegram_binding import TelegramBindingCode
from app.api.dependencies import get_current_active_user
from app.schemas.user import UserResponse
from app.config import settings
import secrets
from datetime import datetime, timedelta, timezone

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
    # Генерируем 6-значный код
    code = secrets.token_hex(3).upper()[:6]  # 6 символов
    
    # Удаляем старые коды пользователя
    db.query(TelegramBindingCode).filter(
        TelegramBindingCode.user_id == current_user.id
    ).delete()
    
    # Сохраняем код в базу данных
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    binding_code = TelegramBindingCode(
        code=code,
        user_id=current_user.id,
        expires_at=expires_at
    )
    db.add(binding_code)
    db.commit()
    
    return {
        "code": code,
        "expires_in": 300,  # секунд
        "bot_username": settings.TELEGRAM_BOT_USERNAME,
        "instructions": f"Откройте Telegram, найдите бота @{settings.TELEGRAM_BOT_USERNAME} и отправьте ему этот код"
    }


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
    # Ищем код в базе данных
    binding_code = db.query(TelegramBindingCode).filter(
        TelegramBindingCode.code == code.upper()
    ).first()
    
    if not binding_code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Код не найден или истек"
        )
    
    # Проверяем срок действия
    if datetime.now(timezone.utc) > binding_code.expires_at:
        db.delete(binding_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Код истек. Пожалуйста, сгенерируйте новый код"
        )
    
    user_id = binding_code.user_id
    
    # Проверяем, не занят ли telegram_id другим пользователем
    existing_user = db.query(User).filter(
        User.telegram_id == telegram_id,
        User.id != user_id
    ).first()
    
    if existing_user:
        db.delete(binding_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Этот Telegram ID уже привязан к другому аккаунту"
        )
    
    # Обновляем пользователя
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        db.delete(binding_code)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден"
        )
    
    user.telegram_id = telegram_id
    db.delete(binding_code)  # Удаляем использованный код
    db.commit()
    db.refresh(user)
    
    return {
        "message": "Telegram успешно привязан",
        "user_id": user.id,
        "telegram_id": user.telegram_id
    }


@router.get("/check-binding-code/{code}")
async def check_binding_code(
    code: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Проверка статуса кода привязки (для фронтенда)
    """
    binding_code = db.query(TelegramBindingCode).filter(
        TelegramBindingCode.code == code.upper()
    ).first()
    
    if not binding_code:
        return {
            "valid": False,
            "message": "Код не найден или истек"
        }
    
    if datetime.now(timezone.utc) > binding_code.expires_at:
        db.delete(binding_code)
        db.commit()
        return {
            "valid": False,
            "message": "Код истек"
        }
    
    if binding_code.user_id != current_user.id:
        return {
            "valid": False,
            "message": "Код не принадлежит текущему пользователю"
        }
    
    return {
        "valid": True,
        "expires_at": binding_code.expires_at.timestamp()
    }

