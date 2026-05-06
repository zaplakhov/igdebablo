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
from typing import Optional, Dict, Any, Tuple
from datetime import date, timedelta

logger = logging.getLogger(__name__)


class TokenValidationError(Exception):
    """Ошибка валидации токена"""
    def __init__(self, message: str, code: str = "VALIDATION_ERROR"):
        super().__init__(message)
        self.code = code


def _extract_http_error_details(error: Exception) -> Tuple[Optional[int], str]:
    """Достаёт status/body из HTTP-ошибок клиентов WB без привязки к конкретной библиотеке."""
    response = getattr(error, "response", None)
    status_code = getattr(response, "status_code", None)

    body = ""
    if response is not None:
        try:
            body = response.text or ""
        except Exception:
            body = ""

        if not body:
            try:
                body = str(response.json())
            except Exception:
                body = ""

    return status_code, f"{error} {body}".strip()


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
    
    # 2. Проверка доступа к финансовым данным Finance API
    try:
        # Запрашиваем данные за последний день для минимальной нагрузки
        today = date.today()
        yesterday = today - timedelta(days=1)
        
        await client.get_finance_sales_report_page(
            date_from=yesterday.isoformat(),
            date_to=today.isoformat(),
            limit=1,
            rrd_id=0,
        )
        result["has_financial_access"] = True
        result["permissions_checked"].append("financial_reports")
        logger.info("Token has financial data access")
    except Exception as e:
        status_code, error_text = _extract_http_error_details(e)
        error_str = error_text.lower()
        if status_code == 429 or "429" in error_str or "too many requests" in error_str:
            raise TokenValidationError(
                "Wildberries временно ограничил проверку токена. Подождите минуту и попробуйте снова.",
                code="WB_RATE_LIMIT",
            )
        if status_code in (401, 403) or "token scope not allowed" in error_str:
            logger.warning(f"Token lacks financial access: {e}")
            raise TokenValidationError(
                "У токена нет доступа к финансовым отчётам WB. "
                "Создайте или обновите токен в личном кабинете Wildberries с категорией 'Финансы'.",
                code="NO_FINANCIAL_ACCESS",
            )

        # Другие ошибки не дают гарантировать, что будущий PnL будет считаться из Finance API.
        logger.warning(f"Could not verify financial access: {e}")
        raise TokenValidationError(
            "Не удалось проверить доступ токена к финансовым отчётам WB. "
            "Попробуйте подключить токен позже.",
            code="FINANCE_VALIDATION_UNAVAILABLE",
        )
    
    # 3. Проверка обязательных прав
    if result["has_financial_access"] is False:
        raise TokenValidationError(
            "У токена нет прав на получение финансовых отчётов. "
            "Для работы сервиса необходим токен с категорией 'Финансы'. "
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
