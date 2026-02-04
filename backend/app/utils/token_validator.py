"""
Утилиты для валидации WB API токенов

Включает:
- Проверку формата токена
- Проверку прав доступа к финансовым данным
- Защиту от дублирования токенов
"""

import hashlib
import base64
import logging
from typing import Optional, Dict, Any
from datetime import date, timedelta

logger = logging.getLogger(__name__)


class TokenValidationError(Exception):
    """Ошибка валидации токена"""
    def __init__(self, message: str, code: str = "VALIDATION_ERROR"):
        super().__init__(message)
        self.code = code


def get_token_hash(api_key: str) -> str:
    """
    Создание хеша токена для проверки дубликатов
    
    Используется SHA-256 для создания уникального идентификатора токена
    без хранения самого токена в открытом виде.
    
    Args:
        api_key: API токен WB
        
    Returns:
        SHA-256 хеш токена
    """
    return hashlib.sha256(api_key.encode('utf-8')).hexdigest()


def validate_token_format(api_key: str) -> bool:
    """
    Проверка формата API токена WB
    
    WB API токены обычно имеют структуру JWT-подобного токена:
    - Минимальная длина ~100 символов
    - Содержит только допустимые символы
    
    Args:
        api_key: API токен WB
        
    Returns:
        True если формат валидный
        
    Raises:
        TokenValidationError: Если формат невалидный
    """
    if not api_key:
        raise TokenValidationError(
            "API токен не может быть пустым",
            code="EMPTY_TOKEN"
        )
    
    # Минимальная длина токена WB
    if len(api_key) < 50:
        raise TokenValidationError(
            "Токен слишком короткий. Убедитесь, что вы скопировали полный токен из личного кабинета WB.",
            code="TOKEN_TOO_SHORT"
        )
    
    # Проверка на наличие пробелов в начале/конце
    if api_key != api_key.strip():
        raise TokenValidationError(
            "Токен содержит пробелы в начале или конце. Удалите лишние пробелы.",
            code="TOKEN_WHITESPACE"
        )
    
    # Проверка на допустимые символы (base64 + JWT разделители)
    import re
    if not re.match(r'^[A-Za-z0-9_\-\.]+$', api_key):
        raise TokenValidationError(
            "Токен содержит недопустимые символы. Проверьте правильность копирования.",
            code="INVALID_CHARACTERS"
        )
    
    return True


async def check_token_permissions(client, required_permissions: list = None) -> Dict[str, Any]:
    """
    Проверка прав доступа токена к необходимым API эндпоинтам
    
    Выполняет тестовые запросы к критическим эндпоинтам для проверки
    наличия необходимых прав у токена.
    
    Args:
        client: WildberriesClient instance
        required_permissions: Список требуемых разрешений
            
    Returns:
        Dict с результатами проверки:
        - has_financial_access: bool - доступ к финансовым данным
        - has_statistics_access: bool - доступ к статистике
        - seller_info: dict - информация о продавце
        
    Raises:
        TokenValidationError: Если критические права отсутствуют
    """
    result = {
        "has_financial_access": False,
        "has_statistics_access": False,
        "seller_info": None,
        "permissions_checked": [],
    }
    
    # 1. Базовая проверка через ping
    try:
        await client.ping()
        result["permissions_checked"].append("ping")
    except Exception as e:
        logger.error(f"Token ping failed: {e}")
        raise TokenValidationError(
            "Токен недействителен или не имеет базовых прав доступа.",
            code="PING_FAILED"
        )
    
    # 2. Проверка доступа к финансовым данным (get_report_detail_by_period)
    try:
        # Запрашиваем данные за последний день для минимальной нагрузки
        today = date.today()
        yesterday = today - timedelta(days=1)
        
        # Делаем тестовый запрос с минимальным периодом
        await client.get_report_detail_by_period(
            date_from=yesterday,
            date_to=today,
            limit=1  # Минимальный лимит для теста
        )
        result["has_financial_access"] = True
        result["permissions_checked"].append("financial_reports")
        logger.info("Token has financial data access")
    except Exception as e:
        error_str = str(e).lower()
        if "403" in error_str or "forbidden" in error_str:
            logger.warning(f"Token lacks financial access: {e}")
            result["has_financial_access"] = False
        elif "401" in error_str or "unauthorized" in error_str:
            raise TokenValidationError(
                "Токен недействителен. Проверьте правильность токена.",
                code="UNAUTHORIZED"
            )
        else:
            # Другие ошибки (сетевые и т.д.) - не блокируем
            logger.warning(f"Could not verify financial access: {e}")
            result["has_financial_access"] = None  # Unknown
    
    # 3. Проверка обязательных прав
    if not result["has_financial_access"]:
        raise TokenValidationError(
            "У токена нет прав на получение финансовых отчётов. "
            "Для работы сервиса необходим токен с правами 'Статистика' и 'Аналитика'. "
            "Создайте новый токен в личном кабинете WB с нужными правами.",
            code="NO_FINANCIAL_ACCESS"
        )
    
    return result


def check_duplicate_token(db, user_id: int, api_key: str) -> Optional[int]:
    """
    Проверка на дублирование токена
    
    Ищет существующий аккаунт с таким же хешем токена.
    
    Args:
        db: Сессия БД
        user_id: ID пользователя
        api_key: API токен для проверки
        
    Returns:
        ID существующего аккаунта если найден дубликат, иначе None
        
    Raises:
        TokenValidationError: Если токен уже используется
    """
    from app.models.wb_account import WBAccount
    from app.utils.encryption import decrypt_token
    
    token_hash = get_token_hash(api_key)
    
    # Получаем все активные аккаунты пользователя
    accounts = db.query(WBAccount).filter(
        WBAccount.user_id == user_id,
        WBAccount.is_active == True
    ).all()
    
    for account in accounts:
        try:
            # Расшифровываем и сравниваем хеши
            decrypted = decrypt_token(account.api_key)
            if get_token_hash(decrypted) == token_hash:
                raise TokenValidationError(
                    "Этот API токен уже добавлен к вашему аккаунту.",
                    code="DUPLICATE_TOKEN"
                )
        except TokenValidationError:
            raise
        except Exception as e:
            # Ошибка расшифровки - пропускаем
            logger.warning(f"Could not decrypt token for account {account.id}: {e}")
            continue
    
    return None
