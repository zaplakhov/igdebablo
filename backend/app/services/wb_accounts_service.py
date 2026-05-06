"""
Сервис для управления аккаунтами Wildberries
"""
from sqlalchemy.orm import Session
from typing import Optional
from fastapi import HTTPException, status
import httpx
from tenacity import RetryError

from app.models.wb_account import WBAccount
from app.services.wb_client import WildberriesClient
from app.utils.encryption import encrypt_token
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class WBAccountsService:
    """Сервис для управления аккаунтами WB"""

    @staticmethod
    async def create_account(
        db: Session, user_id: int, api_key: str, seller_id: Optional[str] = None
    ) -> WBAccount:
        """
        Создание аккаунта Wildberries

        Args:
            db: Сессия БД
            user_id: ID пользователя
            api_key: API токен WB
            seller_id: ID продавца (опционально)

        Returns:
            Созданный аккаунт WB
        """
        # Проверяем валидность токена используя endpoint /ping
        client = None
        try:
            client = WildberriesClient(api_key)
            await client.ping()
        except HTTPException:
            raise
        except httpx.ConnectError as e:
            error_detail = "Не удалось подключиться к API Wildberries."
            if settings.DEBUG:
                error_detail += f" Детали: {str(e)}"
            error_detail += " Проверьте интернет-соединение и доступность api.wildberries.ru"
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=error_detail
            )
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                detail = "Неверный API токен. Проверьте правильность токена и его права доступа."
            elif e.response.status_code == 403:
                detail = "Доступ запрещен. Проверьте права доступа токена в личном кабинете Wildberries."
            elif e.response.status_code == 429:
                detail = "Превышен лимит запросов к API Wildberries. Попробуйте позже."
            else:
                detail = f"Ошибка API Wildberries (код {e.response.status_code}): {str(e)}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=detail
            )
        except RetryError as e:
            last_attempt = getattr(e, 'last_attempt', None)
            if last_attempt and hasattr(last_attempt, 'exception'):
                original_exception = last_attempt.exception()
                if isinstance(original_exception, httpx.ConnectError):
                    detail = "Не удалось подключиться к API Wildberries после нескольких попыток."
                    if settings.DEBUG:
                        detail += f" Детали: {str(original_exception)}"
                    detail += " Проверьте интернет-соединение и доступность api.wildberries.ru"
                elif isinstance(original_exception, httpx.HTTPStatusError):
                    if original_exception.response.status_code == 401:
                        detail = "Неверный API токен. Проверьте правильность токена и его права доступа."
                    elif original_exception.response.status_code == 403:
                        detail = "Доступ запрещен. Проверьте права доступа токена в личном кабинете Wildberries."
                    else:
                        detail = f"Ошибка API Wildberries (код {original_exception.response.status_code}) после нескольких попыток."
                else:
                    error_msg = str(original_exception) if original_exception else str(e)
                    detail = f"Ошибка при проверке токена после нескольких попыток: {error_msg}"
            else:
                error_msg = str(e)
                if "ConnectError" in error_msg or "Connection" in error_msg:
                    detail = "Не удалось подключиться к API Wildberries после нескольких попыток. Проверьте интернет-соединение."
                else:
                    detail = f"Ошибка при проверке токена после нескольких попыток: {error_msg}"
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=detail
            )
        except Exception as e:
            error_msg = str(e)
            if "ConnectError" in error_msg or "Connection" in error_msg:
                detail = "Не удалось подключиться к API Wildberries. Проверьте интернет-соединение и попробуйте позже."
            elif "401" in error_msg or "Unauthorized" in error_msg or "авторизац" in error_msg.lower():
                detail = "Неверный API токен. Проверьте правильность токена и его права доступа."
            elif "403" in error_msg or "Forbidden" in error_msg:
                detail = "Доступ запрещен. Проверьте права доступа токена в личном кабинете Wildberries."
            else:
                detail = f"Ошибка при проверке токена: {error_msg}"

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=detail
            )
        finally:
            if client:
                await client.close()

        # Шифруем API ключ перед сохранением
        encrypted_api_key = encrypt_token(api_key)

        wb_account = WBAccount(
            user_id=user_id,
            api_key=encrypted_api_key,
            seller_id=seller_id,
            is_active=True,
        )
        db.add(wb_account)
        db.commit()
        db.refresh(wb_account)
        return wb_account

    @staticmethod
    async def create_account_v2(
        db: Session, user_id: int, api_key: str, seller_id: Optional[str] = None
    ) -> WBAccount:
        """
        Создание аккаунта Wildberries с улучшенной валидацией (v2)

        Улучшения по сравнению с v1:
        - Проверка формата токена
        - Проверка прав на финансовые данные
        - Защита от дублирования токенов

        Args:
            db: Сессия БД
            user_id: ID пользователя
            api_key: API токен WB
            seller_id: ID продавца (опционально)

        Returns:
            Созданный аккаунт WB

        Raises:
            HTTPException: При ошибке валидации или создания
        """
        from app.utils.token_validator import (
            validate_token_format,
            check_token_permissions,
            check_duplicate_token,
            TokenValidationError,
        )
        logger = logging.getLogger(__name__)

        # 1. Проверка формата токена
        try:
            validate_token_format(api_key)
        except TokenValidationError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )

        # 2. Проверка на дублирование
        try:
            check_duplicate_token(db, user_id, api_key)
        except TokenValidationError as e:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(e)
            )

        # 3. Проверка прав токена
        client = None
        try:
            client = WildberriesClient(api_key)
            permissions = await check_token_permissions(client)
            logger.info(f"Token permissions verified: {permissions}")
        except TokenValidationError as e:
            status_code = status.HTTP_403_FORBIDDEN
            if e.code == "WB_RATE_LIMIT":
                status_code = status.HTTP_429_TOO_MANY_REQUESTS
            elif e.code == "FINANCE_VALIDATION_UNAVAILABLE":
                status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            raise HTTPException(
                status_code=status_code,
                detail=str(e)
            )
        except httpx.ConnectError as e:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Не удалось подключиться к API Wildberries. Проверьте интернет-соединение."
            )
        except Exception as e:
            logger.error(f"Token validation error: {e}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Ошибка при проверке токена: {str(e)}"
            )
        finally:
            if client:
                await client.close()

        # 4. Шифрование и сохранение
        encrypted_api_key = encrypt_token(api_key)

        wb_account = WBAccount(
            user_id=user_id,
            api_key=encrypted_api_key,
            seller_id=seller_id,
            is_active=True,
        )
        db.add(wb_account)
        db.commit()
        db.refresh(wb_account)

        logger.info(f"WB account created: id={wb_account.id}, user_id={user_id}")
        return wb_account

    @staticmethod
    def delete_account(db: Session, user_id: int, account_id: int) -> None:
        """Удаляет аккаунт WB и связанные данные через service-слой."""
        from app.models.order_data import OrderData
        from app.models.sales_data import SalesData
        from app.models.sync_task import SyncTask
        from app.repositories.wb_repository import WBRepository

        try:
            account = WBRepository.get_account_for_user(db, user_id, account_id)
            if not account:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Аккаунт не найден",
                )

            account.first_sync_task_id = None
            db.commit()

            db.query(SyncTask).filter(SyncTask.wb_account_id == account_id).delete()
            db.query(OrderData).filter(OrderData.wb_account_id == account_id).delete()
            db.query(SalesData).filter(SalesData.wb_account_id == account_id).delete()
            db.delete(account)
            db.commit()
        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            logger.error(f"Ошибка при удалении аккаунта WB {account_id}: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Ошибка при удалении аккаунта: {e}",
            )
