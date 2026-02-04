"""
Сервис для работы с Wildberries
"""
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, datetime, timedelta
from typing import List, Optional, Dict
from decimal import Decimal
from fastapi import HTTPException, status
import httpx
from tenacity import RetryError

from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.models.cost_price import CostPrice
from app.services.wb_client import WildberriesClient
from app.utils.wb_parser import normalize_sales_data, calculate_unit_economics, classify_operation
from app.utils.encryption import encrypt_token, decrypt_token
from app.config import settings
from app.services.commission_service import CommissionService
from app.services.metrics_service import MetricsService


class WBService:
    """Сервис для работы с данными Wildberries"""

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
        # Это идеально подходит для токенов только на чтение данных
        client = None
        try:
            client = WildberriesClient(api_key)
            # Используем простой ping endpoint для проверки подключения
            await client.ping()
        except HTTPException:
            # Пробрасываем HTTPException как есть
            raise
        except httpx.ConnectError as e:
            # Ошибка подключения к серверу
            error_detail = "Не удалось подключиться к API Wildberries."
            # Добавляем дополнительную информацию в режиме отладки
            if settings.DEBUG:
                error_detail += f" Детали: {str(e)}"
            error_detail += " Проверьте интернет-соединение и доступность api.wildberries.ru"
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=error_detail
            )
        except httpx.HTTPStatusError as e:
            # Ошибка HTTP статуса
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
            # Ошибка после всех попыток повтора
            # Проверяем исходную ошибку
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
            # Другие ошибки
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
            # Закрываем клиент в любом случае
            if client:
                await client.close()

        # Шифруем API ключ перед сохранением
        encrypted_api_key = encrypt_token(api_key)
        
        # Создаем аккаунт
        wb_account = WBAccount(
            user_id=user_id,
            api_key=encrypted_api_key,  # Сохраняем зашифрованный токен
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
        import logging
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
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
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
    async def sync_sales_data(
        db: Session,
        wb_account_id: int,
        date_from: date,
        date_to: date,
    ) -> int:
        """
        Синхронизация данных о продажах из WB API
        
        Args:
            db: Сессия БД
            wb_account_id: ID аккаунта WB
            date_from: Дата начала периода
            date_to: Дата окончания периода
            
        Returns:
            Количество синхронизированных записей
        """
        # Получаем аккаунт
        wb_account = db.query(WBAccount).filter(
            WBAccount.id == wb_account_id
        ).first()
        if not wb_account:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Аккаунт WB не найден"
            )

        # Расшифровываем API ключ перед использованием
        decrypted_api_key = decrypt_token(wb_account.api_key)
        
        # Получаем данные из WB API
        import logging
        logger = logging.getLogger(__name__)
        
        print(f"[WB SYNC DEBUG] Starting sync for account {wb_account_id}, user {wb_account.user_id}, period {date_from} - {date_to}")
        async with WildberriesClient(decrypted_api_key) as client:
            sales = await client.get_sales(
                date_from.isoformat(), date_to.isoformat()
            )
        
        print(f"[WB SYNC DEBUG] Received {len(sales)} sales from API")
        logger.info(f"WB Sync: Получено {len(sales)} продаж от API для периода {date_from} - {date_to}")
        
        # Проверяем наличие возвратов в данных от API
        returns_in_api = []
        for sale in sales:
            quantity = sale.get("quantity", 1)
            if isinstance(quantity, (int, float)) and quantity < 0:
                returns_in_api.append(sale)
        
        logger.info(f"WB Sync: Найдено {len(returns_in_api)} возвратов в данных от API")
        if len(returns_in_api) > 0:
            sample_return = returns_in_api[0]
            logger.info(f"WB Sync: Пример возврата из API: nmId={sample_return.get('nmId')}, "
                       f"date={sample_return.get('date')}, quantity={sample_return.get('quantity')}, "
                       f"priceWithDisc={sample_return.get('priceWithDisc')}, "
                       f"finishedPrice={sample_return.get('finishedPrice')}")
        
        # Детальная диагностика полученных данных
        if sales and len(sales) > 0:
            # Проверяем диапазон дат в полученных данных
            dates_in_sales = []
            for sale in sales[:20]:  # Проверяем первые 20
                sale_date = sale.get("date", "")
                if sale_date:
                    dates_in_sales.append(sale_date)
            if dates_in_sales:
                logger.info(f"WB Sync: Примеры дат в полученных продажах: {dates_in_sales[:10]}")
            
            # Проверяем наличие ключевых полей
            sample_sale = sales[0]
            has_nm_id = "nmId" in sample_sale
            has_price = "priceWithDisc" in sample_sale
            has_commission = "commissionAmount" in sample_sale
            has_delivery = "deliveryRub" in sample_sale
            logger.info(f"WB Sync: Наличие полей в данных - nmId: {has_nm_id}, priceWithDisc: {has_price}, "
                       f"commissionAmount: {has_commission}, deliveryRub: {has_delivery}")
            logger.info(f"WB Sync: Пример первой продажи (первые поля): {dict(list(sample_sale.items())[:10])}")
        else:
            logger.warning(f"WB Sync: ВНИМАНИЕ! API вернул 0 продаж для периода {date_from} - {date_to}")
        
        # Проверяем, есть ли финансовые данные в первой записи
        if sales and len(sales) > 0:
            first_sale = sales[0]
            has_commission = "commissionAmount" in first_sale or first_sale.get("commissionAmount", 0) != 0
            has_delivery = "deliveryRub" in first_sale or first_sale.get("deliveryRub", 0) != 0
            logger.info(f"WB Sync: Проверка финансовых данных - commissionAmount: {has_commission}, deliveryRub: {has_delivery}")
            if not has_commission and not has_delivery:
                logger.warning(f"WB Sync: ВНИМАНИЕ! Финансовые данные отсутствуют. "
                             f"Возможно, у токена нет прав на финансовые данные. "
                             f"Поля первой записи: {list(first_sale.keys())}")

        # Получаем себестоимость для всех SKU пользователя
        cost_prices = {
            cp.sku: cp.cost_price
            for cp in db.query(CostPrice).filter(
                CostPrice.user_id == wb_account.user_id
            ).all()
        }

        # Сохраняем данные в БД с использованием bulk операций
        count = 0
        skipped_existing = 0
        skipped_invalid = 0
        total_commission = 0
        total_logistics = 0
        returns_saved = 0
        
        # Проверяем, сколько записей уже есть в БД для этого периода
        existing_count = db.query(SalesData).filter(
            SalesData.user_id == wb_account.user_id,
            SalesData.wb_account_id == wb_account_id,
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
        ).count()
        print(f"[WB SYNC DEBUG] Existing records in DB: {existing_count}")
        logger.info(f"WB Sync: В БД уже есть {existing_count} записей для периода {date_from} - {date_to}")
        
        # Получаем существующие srid для быстрой проверки (оптимизация)
        existing_srids = set(
            db.query(SalesData.srid).filter(
                SalesData.user_id == wb_account.user_id,
                SalesData.wb_account_id == wb_account_id,
                SalesData.srid.isnot(None)
            ).distinct().all()
        )
        existing_srids = {s[0] for s in existing_srids if s[0]}
        logger.info(f"WB Sync: Найдено {len(existing_srids)} существующих srid для быстрой проверки")
        
        # Подготавливаем данные для bulk вставки
        bulk_insert_data = []
        BULK_BATCH_SIZE = 500  # Размер батча для bulk операций
        
        for idx, sale in enumerate(sales):
            try:
                # Нормализуем данные
                normalized = normalize_sales_data(
                    sale, cost_prices.get(sale.get("supplierArticle"))
                )

                # Классифицируем операцию
                operation_type = classify_operation(normalized)

                # Логируем первую нормализованную запись с типом операции (расширенное логирование)
                if idx == 0:
                    logger.info(f"WB Sync: Пример нормализованной записи: nm_id={normalized.get('nm_id')}, "
                               f"sale_dt={normalized.get('sale_dt')}, price={normalized.get('price')}, "
                               f"payment_reason={normalized.get('payment_reason')}, "
                               f"document_type={normalized.get('document_type')}, "
                               f"operation_type={operation_type}, "
                               f"return_quantity={normalized.get('return_quantity')}, "
                               f"srid={normalized.get('srid')}")

                # Проверяем, не существует ли уже такая запись
                # Приоритет: srid (уникальный идентификатор WB) - используем быструю проверку через set
                srid = normalized.get("srid")
                is_existing = False
                
                if srid and srid in existing_srids:
                    # Проверяем точно через запрос только если srid найден в set
                    existing = db.query(SalesData).filter(
                        SalesData.user_id == wb_account.user_id,
                        SalesData.wb_account_id == wb_account_id,
                        SalesData.srid == srid
                    ).first()
                    if existing:
                        is_existing = True
                elif not srid:
                    # Fallback на старую логику если нет srid
                    existing = db.query(SalesData).filter(
                        SalesData.user_id == wb_account.user_id,
                        SalesData.wb_account_id == wb_account_id,
                        SalesData.nm_id == normalized["nm_id"],
                        SalesData.sale_dt == normalized["sale_dt"],
                    ).first()
                    if existing:
                        is_existing = True

                if not is_existing:
                    # Подготавливаем данные для bulk вставки
                    insert_dict = {
                        "user_id": wb_account.user_id,
                        "wb_account_id": wb_account_id,
                        "operation_type": operation_type,
                        **normalized
                    }
                    bulk_insert_data.append(insert_dict)
                    count += 1
                    # Суммируем для статистики
                    total_commission += float(normalized.get("commission", 0))
                    total_logistics += float(normalized.get("logistics", 0))
                    
                    # Добавляем srid в set для последующих проверок
                    if srid:
                        existing_srids.add(srid)
                    
                    # Выполняем bulk вставку батчами
                    if len(bulk_insert_data) >= BULK_BATCH_SIZE:
                        try:
                            db.bulk_insert_mappings(SalesData, bulk_insert_data)
                            db.commit()
                            logger.info(f"WB Sync: Bulk вставка {len(bulk_insert_data)} записей (всего обработано: {count})")
                            bulk_insert_data = []
                        except Exception as e:
                            db.rollback()
                            logger.error(f"WB Sync: Ошибка bulk вставки: {e}")
                            # Fallback на обычную вставку при ошибке
                            for item in bulk_insert_data:
                                try:
                                    sales_data = SalesData(**item)
                                    db.add(sales_data)
                                except:
                                    pass
                            db.commit()
                            bulk_insert_data = []
                else:
                    skipped_existing += 1
            except Exception as e:
                skipped_invalid += 1
                logger.warning(f"WB Sync: Ошибка обработки продажи {idx}: {e}, данные: {dict(list(sale.items())[:5])}")
                continue
        
        # Вставляем оставшиеся записи
        if bulk_insert_data:
            try:
                db.bulk_insert_mappings(SalesData, bulk_insert_data)
                db.commit()
                logger.info(f"WB Sync: Финальная bulk вставка {len(bulk_insert_data)} записей")
            except Exception as e:
                db.rollback()
                logger.error(f"WB Sync: Ошибка финальной bulk вставки: {e}")
                # Fallback на обычную вставку
                for item in bulk_insert_data:
                    try:
                        sales_data = SalesData(**item)
                        db.add(sales_data)
                    except:
                        pass
                db.commit()

        # Обновляем время последней синхронизации
        wb_account.last_sync_at = datetime.utcnow()
        db.commit()
        
        # Инвалидируем кэш KPI для пользователя после синхронизации
        try:
            from app.utils.cache import invalidate_kpi_cache
            invalidate_kpi_cache(wb_account.user_id, wb_account_id)
            logger.info(f"WB Sync: Кэш KPI инвалидирован для user_id={wb_account.user_id}")
        except Exception as e:
            logger.warning(f"WB Sync: Ошибка инвалидации кэша (не критично): {e}")
        
        logger.info(f"WB Sync: Обработано {len(sales)} продаж. "
                   f"Сохранено новых: {count}, пропущено (уже есть): {skipped_existing}, "
                   f"пропущено (ошибка): {skipped_invalid}. "
                   f"Возвратов в API: {len(returns_in_api)}, возвратов сохранено: {returns_saved}. "
                   f"Суммарные расходы: commission={total_commission:.2f}, logistics={total_logistics:.2f}")

        print(f"[WB SYNC DEBUG] FINISHED: processed={len(sales)}, saved={count}, skipped={skipped_existing}, invalid={skipped_invalid}")
        return count

    @staticmethod
    def get_sales_data(
        db: Session,
        user_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        category: Optional[str] = None,
        sku: Optional[str] = None,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> List[SalesData]:
        """
        Получение данных о продажах с фильтрами
        
        Args:
            db: Сессия БД
            user_id: ID пользователя
            date_from: Дата начала (опционально)
            date_to: Дата окончания (опционально)
            category: Категория (опционально)
            sku: SKU (опционально)
            wb_account_id: ID аккаунта WB (опционально)
            delivery_type: Тип доставки FBO или FBS (опционально)
            
        Returns:
            Список данных о продажах
        """
        import logging
        logger = logging.getLogger(__name__)
        
        query = db.query(SalesData).filter(SalesData.user_id == user_id)

        if date_from:
            query = query.filter(SalesData.sale_dt >= date_from)
        if date_to:
            query = query.filter(SalesData.sale_dt <= date_to)
        if category:
            query = query.filter(SalesData.category == category)
        if sku:
            query = query.filter(SalesData.sku == sku)
        if wb_account_id:
            query = query.filter(SalesData.wb_account_id == wb_account_id)
        if delivery_type:
            query = query.filter(SalesData.delivery_type == delivery_type)

        # Логирование для диагностики
        import sys
        sys.stderr.write(f"[GET_SALES_DEBUG] Fetching sales for user_id={user_id}, from={date_from}, to={date_to}\n")
        
        result = query.order_by(SalesData.sale_dt.desc()).all()
        sys.stderr.write(f"[GET_SALES_DEBUG] Found {len(result)} records\n")
        
        if len(result) > 0:
            sys.stderr.write(f"[GET_SALES_DEBUG] First record: {result[0].sku} - {result[0].price}\n")
        sys.stderr.flush()
        
        # Проверяем, есть ли данные в БД для этого пользователя и аккаунта
        total_count = db.query(SalesData).filter(SalesData.user_id == user_id).count()
        if wb_account_id:
            account_count = db.query(SalesData).filter(
                SalesData.user_id == user_id,
                SalesData.wb_account_id == wb_account_id
            ).count()
        else:
            account_count = total_count
        
        # Проверяем диапазон дат в БД
        if total_count > 0:
            min_date = db.query(func.min(SalesData.sale_dt)).filter(
                SalesData.user_id == user_id
            ).scalar()
            max_date = db.query(func.max(SalesData.sale_dt)).filter(
                SalesData.user_id == user_id
            ).scalar()
            logger.info(f"WB get_sales_data: Запрос для периода {date_from} - {date_to}, "
                       f"найдено {len(result)} записей. "
                       f"Всего в БД: {total_count} записей (для аккаунта: {account_count}), "
                       f"диапазон дат в БД: {min_date} - {max_date}")
        else:
            logger.warning(f"WB get_sales_data: В БД нет данных для пользователя {user_id}")
        
        return result

    @staticmethod
    def get_unit_economics(
        db: Session,
        user_id: int,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        group_by: str = "sku",  # "sku" или "category"
        category: Optional[str] = None,
        sku: Optional[str] = None,
    ) -> List[Dict]:
        """
        Получение unit economics данных
        
        Args:
            db: Сессия БД
            user_id: ID пользователя
            date_from: Дата начала (опционально)
            date_to: Дата окончания (опционально)
            group_by: Группировка ("sku" или "category")
            category: Фильтр по категории (опционально)
            sku: Фильтр по SKU (опционально)
            
        Returns:
            Список агрегированных данных
        """
        sales_data = WBService.get_sales_data(
            db, user_id, date_from, date_to, category, sku
        )

        # Группируем данные
        grouped = {}
        for sale in sales_data:
            key = getattr(sale, group_by) or "unknown"
            # Если группируем по SKU, то ключом будет tuple (sku, category, nm_id) для сохранения контекста
            # Если по категории, то просто category
            
            if group_by == "sku":
                # Для SKU сохраняем больше метаданных
                key = (sale.sku, sale.category, sale.nm_id)
            
            if key not in grouped:
                grouped[key] = []
            
            # Собираем данные для расчета экономики
            sale_dict = {
                "price": sale.price,
                "quantity": sale.quantity,
                "cost_price": sale.cost_price or Decimal(0),
                "commission": sale.commission or Decimal(0),
                "logistics": sale.logistics or Decimal(0),
                "storage_fee": sale.storage_fee or Decimal(0),
                "penalty": sale.penalty or Decimal(0),
                "acquiring_fee": sale.acquiring_fee or Decimal(0),
                "advertising": sale.advertising or Decimal(0),
                "profit": sale.profit or Decimal(0),
                "cashback_commission_change": sale.cashback_commission_change or Decimal(0)
            }
            grouped[key].append(sale_dict)

        # Рассчитываем показатели для каждой группы
        result = []
        for key, items in grouped.items():
            economics = calculate_unit_economics(items)
            
            if group_by == "sku":
                sku_val, cat_val, nm_id_val = key
                result.append({
                    "sku": sku_val,
                    "category": cat_val,
                    "nm_id": nm_id_val,
                    **economics
                })
            else:
                result.append({
                    "category": key,
                    **economics
                })

        return result

    @staticmethod
    def get_dashboard_kpis_v2(
        db: Session,
        user_id: int,
        date_from: date,
        date_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> Dict:
        """
        Получение KPI для дашборда с использованием MetricsService (v2)
        
        Рефакторинг старого метода с разделением ответственности:
        - Получение данных из БД (этот метод)
        - Расчёт метрик (MetricsService)
        - Кэширование (cache utils)
        
        Args:
            db: Сессия БД
            user_id: ID пользователя
            date_from: Дата начала
            date_to: Дата окончания
            wb_account_id: ID аккаунта WB (опционально)
            delivery_type: Тип доставки FBO или FBS (опционально)
            
        Returns:
            Словарь с KPI
        """
        import logging
        from app.utils.cache import get_cached_kpi, cache_kpi
        logger = logging.getLogger(__name__)
        
        logger.info(f"WB KPI v2: Запрос данных для периода {date_from} - {date_to}")
        
        # 1. Проверка кэша
        date_from_str = date_from.isoformat() if hasattr(date_from, 'isoformat') else str(date_from)
        date_to_str = date_to.isoformat() if hasattr(date_to, 'isoformat') else str(date_to)
        cached_kpi = get_cached_kpi(user_id, date_from_str, date_to_str, wb_account_id, delivery_type)
        if cached_kpi is not None:
            logger.info("WB KPI v2: Данные из кэша")
            for key, value in cached_kpi.items():
                if isinstance(value, str) and ('.' in value or value.isdigit()):
                    try:
                        cached_kpi[key] = Decimal(value)
                    except:
                        pass
            return cached_kpi
        
        # 2. Получение WB аккаунтов
        wb_accounts_query = db.query(WBAccount).filter(WBAccount.user_id == user_id)
        if wb_account_id:
            wb_accounts_query = wb_accounts_query.filter(WBAccount.id == wb_account_id)
        wb_accounts = wb_accounts_query.all()
        
        if not wb_accounts:
            logger.warning(f"WB KPI v2: У пользователя {user_id} нет WB аккаунтов")
            return {
                "sales": Decimal(0),
                "revenue": Decimal(0),
                "cost": Decimal(0),
                "expenses": Decimal(0),
                "gross_profit": Decimal(0),
                "returns": Decimal(0),
                "returns_percent": Decimal(0),
                "returns_quantity": 0,
                "advertising": Decimal(0),
            }
        
        wb_account_ids = [acc.id for acc in wb_accounts]
        
        # 3. Получение данных о продажах
        sales_query = db.query(SalesData).filter(
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to,
            SalesData.wb_account_id.in_(wb_account_ids)
        )
        if delivery_type:
            sales_query = sales_query.filter(SalesData.delivery_type == delivery_type)
        
        sales_data = sales_query.all()
        logger.info(f"WB KPI v2: Получено {len(sales_data)} записей")
        
        # 4. Получение расходов на рекламу
        from app.models.wb_advert_stats import WBAdvertStats
        advertising_total = db.query(
            func.sum(WBAdvertStats.spend)
        ).filter(
            WBAdvertStats.user_id == user_id,
            WBAdvertStats.wb_account_id.in_(wb_account_ids),
            WBAdvertStats.date >= date_from,
            WBAdvertStats.date <= date_to
        ).scalar() or Decimal(0)
        
        # 5. Расчёт метрик через MetricsService
        kpis = MetricsService.calculate_all_kpis(
            sales_data=sales_data,
            advertising_total=advertising_total
        )
        
        # 6. Формирование результата (для обратной совместимости)
        result = {
            "sales": kpis["sales"],
            "revenue": kpis["revenue"],
            "cost": kpis["cost"],
            "expenses": kpis["expenses"],
            "gross_profit": kpis["gross_profit"],
            "returns": kpis["returns"],
            "returns_percent": kpis["returns_percent"],
            "returns_quantity": kpis["returns_quantity"],
            "advertising": kpis["advertising"],
        }
        
        # 7. Сохранение в кэш
        cache_data = {k: str(v) if isinstance(v, Decimal) else v for k, v in result.items()}
        cache_kpi(user_id, date_from_str, date_to_str, wb_account_id, delivery_type, cache_data, ttl=600)
        
        logger.info(f"WB KPI v2: revenue={result['revenue']}, expenses={result['expenses']}, profit={result['gross_profit']}")
        
        return result

    @staticmethod
    def get_dashboard_kpis(
        db: Session,
        user_id: int,
        date_from: date,
        date_to: date,
        wb_account_id: Optional[int] = None,
        delivery_type: Optional[str] = None,
    ) -> Dict:
        """
        Получение KPI для дашборда с кэшированием
        
        Args:
            db: Сессия БД
            user_id: ID пользователя
            date_from: Дата начала
            date_to: Дата окончания
            wb_account_id: ID аккаунта WB (опционально)
            delivery_type: Тип доставки FBO или FBS (опционально)
            
        Returns:
            Словарь с KPI
        """
        import logging
        from app.models.sales_data import SalesData
        from app.utils.cache import get_cached_kpi, cache_kpi
        logger = logging.getLogger(__name__)
        
        logger.info(f"WB KPI: Запрос данных для периода {date_from} - {date_to}, "
                   f"user_id={user_id}, wb_account_id={wb_account_id}, delivery_type={delivery_type}")
        
        # Пытаемся получить из кэша
        date_from_str = date_from.isoformat() if hasattr(date_from, 'isoformat') else str(date_from)
        date_to_str = date_to.isoformat() if hasattr(date_to, 'isoformat') else str(date_to)
        cached_kpi = get_cached_kpi(user_id, date_from_str, date_to_str, wb_account_id, delivery_type)
        if cached_kpi is not None:
            logger.info(f"WB KPI: Данные получены из кэша для периода {date_from} - {date_to}")
            # Конвертируем Decimal обратно из строк (Decimal уже импортирован в начале файла)
            for key, value in cached_kpi.items():
                if isinstance(value, str) and ('.' in value or value.isdigit()):
                    try:
                        cached_kpi[key] = Decimal(value)
                    except:
                        pass
            return cached_kpi
        
        # Получаем WB аккаунты пользователя
        from app.models.wb_account import WBAccount
        wb_accounts_query = db.query(WBAccount).filter(WBAccount.user_id == user_id)
        
        # Если указан wb_account_id, фильтруем по нему
        if wb_account_id:
            wb_accounts_query = wb_accounts_query.filter(WBAccount.id == wb_account_id)
        
        wb_accounts = wb_accounts_query.all()
        
        if not wb_accounts:
            logger.warning(f"WB KPI: У пользователя {user_id} нет WB аккаунтов")
            return {
                "sales": Decimal(0),
                "revenue": Decimal(0),
                "cost": Decimal(0),
                "expenses": Decimal(0),
                "gross_profit": Decimal(0),
                "returns": Decimal(0),
                "returns_percent": Decimal(0),
                "returns_quantity": 0,
            }
        
        wb_account_ids = [acc.id for acc in wb_accounts]
        logger.info(f"WB KPI: Найдены WB аккаунты пользователя {user_id}: {wb_account_ids}")
         
         # Получаем sales_data по wb_account_id (НЕ по user_id!)
         
        sales_data = db.query(SalesData).filter(
            SalesData.sale_dt >= date_from,
            SalesData.sale_dt <= date_to
        )
         
        # Фильтруем по WB аккаунтам пользователя
        sales_data = sales_data.filter(SalesData.wb_account_id.in_(wb_account_ids))
         
        # Фильтр по delivery_type если указан
        if delivery_type:
            sales_data = sales_data.filter(SalesData.delivery_type == delivery_type)
         
        sales_data = sales_data.all()

        # Диагностика: считаем количество продаж по типам доставки
        fbo_count = sum(1 for sale in sales_data if sale.delivery_type == "FBO")
        fbs_count = sum(1 for sale in sales_data if sale.delivery_type == "FBS")
        null_count = sum(1 for sale in sales_data if not sale.delivery_type)

        # Проверяем наличие возвратов в исходных данных
        returns_in_original = [s for s in sales_data if s.quantity < 0]
        logger.info(f"WB KPI: Получено {len(sales_data)} записей из БД для периода {date_from} - {date_to}. "
                   f"Распределение по типам: FBO={fbo_count}, FBS={fbs_count}, NULL={null_count}. "
                   f"Возвратов в исходных данных: {len(returns_in_original)}")
        if len(returns_in_original) > 0:
            sample_return = returns_in_original[0]
            logger.info(f"WB KPI: Пример возврата из БД: nm_id={sample_return.nm_id}, date={sample_return.sale_dt}, "
                       f"quantity={sample_return.quantity}, price={sample_return.price}")

        # Получаем расходы на рекламу из WBAdvertStats
        from app.models.wb_advert_stats import WBAdvertStats
        from sqlalchemy import func
        
        advertising_expenses_query = db.query(
            func.sum(WBAdvertStats.spend)
        ).filter(
            WBAdvertStats.user_id == user_id,
            WBAdvertStats.wb_account_id.in_(wb_account_ids),
            WBAdvertStats.date >= date_from,
            WBAdvertStats.date <= date_to
        )
        
        total_advertising_from_stats = advertising_expenses_query.scalar() or Decimal(0)
        logger.info(f"WB KPI: Расходы на рекламу из WBAdvertStats за период: {total_advertising_from_stats}")
        
        total_sales = Decimal(0)
        total_revenue = Decimal(0)
        total_for_pay = Decimal(0)  # Сумма "К перечислению" (forPay)
        total_logistics = Decimal(0)  # Сумма логистики (из logistics_delivery)
        total_cost = Decimal(0)
        total_expenses = Decimal(0)
        total_returns = Decimal(0)
        total_quantity_sold = 0  # Общее количество проданного товара
        total_quantity_returned = 0  # Общее количество возвращенного товара
        
        sales_with_expenses = 0
        sales_without_expenses = 0
        
        # Проверка на дубликаты по комбинации nm_id, sale_dt, operation_type (важно!)
        # Обрабатываем все записи без дедупликации
        # Дедупликация удалена согласно PLAN_FIX_WB_DATA.md
        # Теперь все записи из WB API сохраняются и учитываются в KPI
        logger.info(f"WB KPI: Обрабатываем {len(sales_data)} записей без дедупликации")

        # Считаем возвраты по operation_type для диагностики
        returns_count = sum(1 for s in sales_data if s.operation_type == 'return')
        sales_count = sum(1 for s in sales_data if s.operation_type == 'sale')

        logger.info(f"WB KPI: В данных: продаж={sales_count}, возвратов={returns_count}")

        # Обрабатываем все записи
        for sale in sales_data:
            # Получаем цену, если она None или 0, используем 0
            sale_price = Decimal(str(sale.price or 0))
            sale_amount = sale_price * sale.quantity
            
            # Определяем тип операции на основе классификации
            op_type = sale.operation_type
            is_sale = op_type == 'sale'
            is_return = op_type == 'return'
            is_logistics_delivery = op_type == 'logistics_delivery'
            
            if is_sale:
                # ПРОДАЖА
                total_sales += sale_amount
                total_quantity_sold += sale.quantity
                commission = Decimal(str(sale.commission or 0))
                logistics = Decimal(str(sale.logistics or 0))
                
                # Если комиссия = 0, пытаемся получить из справочника
                if commission == 0 and sale.category and sale_price > 0:
                    commission = CommissionService.get_or_calculate_commission(
                        db, sale.category, sale_price, commission
                    )
                    # Комиссия рассчитывается на единицу товара, умножаем на количество
                    commission = commission * sale.quantity
                
                cost_price_amount = Decimal(0)
                if sale.cost_price:
                    cost_price_amount = sale.cost_price * abs(sale.quantity)
                    total_cost += cost_price_amount
                
                # Расходы включают все типы расходов
                # Расходы = Себестоимость + Комиссия + Хранение + Реклама + Штрафы + Эквайринг + Логистика + Cashback
                storage_fee = Decimal(str(sale.storage_fee or 0))
                penalty = Decimal(str(sale.penalty or 0))
                acquiring_fee = Decimal(str(sale.acquiring_fee or 0))
                advertising = Decimal(str(sale.advertising or 0))
                cashback_commission_change = Decimal(str(sale.cashback_commission_change or 0))

                total_expenses += cost_price_amount + commission + logistics + storage_fee + abs(penalty) + acquiring_fee + advertising + cashback_commission_change

                # Расчет "К перечислению" (forPay) = цена продажи - все расходы (кроме себестоимости)
                # forPay = price - commission - logistics - storage_fee - penalty - acquiring_fee - advertising - cashback_commission_change
                if sale_price > 0:
                    sale_for_pay = sale_amount - commission - logistics - storage_fee - abs(penalty) - acquiring_fee - advertising - cashback_commission_change
                    # "К перечислению" не может быть отрицательным для продажи
                    if sale_for_pay < 0:
                        logger.warning(f"WB KPI: Отрицательное 'К перечислению' для продажи: nm_id={sale.nm_id}, "
                                     f"price={sale_price}, for_pay={sale_for_pay}, расходы={commission + logistics + storage_fee + abs(penalty) + acquiring_fee + advertising + cashback_commission_change}. "
                                     f"Устанавливаем в 0.")
                        sale_for_pay = Decimal(0)
                else:
                    if commission > 0 or logistics > 0 or storage_fee > 0 or penalty != 0 or acquiring_fee > 0 or advertising > 0 or cashback_commission_change > 0:
                        logger.warning(f"WB KPI: Запись с нулевой ценой, но с расходами: nm_id={sale.nm_id}, "
                                     f"расходы={commission + logistics + storage_fee + abs(penalty) + acquiring_fee + advertising + cashback_commission_change}. "
                                     f"Расходы будут учтены, но 'К перечислению' = 0.")
                    sale_for_pay = Decimal(0)

                total_for_pay += sale_for_pay

                # Статистика для диагностики
                if float(commission) > 0 or float(logistics) > 0 or float(storage_fee) > 0 or float(penalty) != 0 or float(acquiring_fee) > 0 or float(advertising) > 0 or float(cashback_commission_change) > 0:
                    sales_with_expenses += 1
                else:
                    sales_without_expenses += 1
                    
            elif is_return:
                # ВОЗВРАТ
                # Для возвратов сумма уже может быть отрицательной (если quantity < 0 и price > 0)
                # или положительной (если в данных WB она записана как возврат с positive price)
                # В любом случае добавляем абсолютное значение к возвратам
                total_returns += abs(sale_amount)
                total_quantity_returned += abs(sale.quantity)
                
                # Вычитаем себестоимость возвращенного товара из расходов
                if sale.cost_price:
                    return_cost = sale.cost_price * abs(sale.quantity)
                    total_cost -= return_cost
                    total_expenses -= return_cost
                
                # Вычитаем расходы по возврату
                return_commission = Decimal(str(sale.commission or 0))
                return_logistics = Decimal(str(sale.logistics or 0))
                return_storage_fee = Decimal(str(sale.storage_fee or 0))
                return_penalty = Decimal(str(sale.penalty or 0))
                return_acquiring_fee = Decimal(str(sale.acquiring_fee or 0))
                return_advertising = Decimal(str(sale.advertising or 0))
                
                # Расчет "К перечислению" для возврата
                return_for_pay = abs(sale_amount) - return_commission - return_logistics - return_storage_fee - abs(return_penalty) - return_acquiring_fee - return_advertising
                total_for_pay -= return_for_pay
                
                # Вычитаем расходы по возврату, если они отрицательные
                if return_commission < 0:
                    total_expenses += return_commission
                if return_logistics < 0:
                    total_expenses += return_logistics
                if return_storage_fee < 0:
                    total_expenses += return_storage_fee
                if return_penalty < 0:
                    total_expenses += return_penalty
                if return_acquiring_fee < 0:
                    total_expenses += return_acquiring_fee
                if return_advertising < 0:
                    total_expenses += return_advertising
                    
            elif is_logistics_delivery:
                # ЛОГИСТИКА - добавляем только логистику к расходам
                # НЕ добавляем cost_price (это стоимость доставки для WB, а не расход продавца)
                logistics = Decimal(str(sale.logistics) or 0)
                if logistics != 0:
                    total_logistics += logistics
                    total_expenses += logistics

            # Выручка = сумма продано - сумма возвратов
            total_revenue = total_sales - total_returns

            # Убеждаемся, что себестоимость, расходы и сумма к перечислению не стали отрицательными после вычитания возвратов
            if total_cost < 0:
                logger.warning(f"WB KPI: Себестоимость стала отрицательной ({total_cost}) после вычитания возвратов. Устанавливаем в 0.")
                total_cost = Decimal(0)
            if total_expenses < 0:
                logger.warning(f"WB KPI: Расходы стали отрицательными ({total_expenses}) после вычитания возвратов. Устанавливаем в 0.")
                total_expenses = Decimal(0)
                if total_for_pay < 0:
                    logger.warning(f"WB KPI: Сумма 'К перечислению' стала отрицательной ({total_for_pay}) после вычитания возвратов. Устанавливаем в 0.")
                    total_for_pay = Decimal(0)

                if sales_without_expenses > 0:
                    logger.warning(f"WB KPI: {sales_without_expenses} продаж без расходов из {len(sales_data)}. "
                                  f"Возможно, у токена нет прав на финансовые данные.")

                logger.info(f"WB KPI: Расчет для периода {date_from} - {date_to}: "
                           f"всего записей={len(sales_data)}, "
                           f"sales={total_sales}, revenue={total_revenue}, for_pay={total_for_pay}, "
                           f"total_logistics={total_logistics}, cost={total_cost}, "
                           f"expenses={total_expenses}, quantity_sold={total_quantity_sold}, "
                           f"returns={total_returns}, quantity_returned={total_quantity_returned}, "
                           f"продаж с расходами={sales_with_expenses}, без расходов={sales_without_expenses}")

                # Дополнительная диагностика для возвратов
                if total_returns == 0 and len(sales_data) > 0:
                        # Проверяем, есть ли записи с operation_type = 'return' в исходных данных
                        return_records = sum(1 for s in sales_data if s.operation_type == 'return')
                        logger.info(f"WB KPI: Возвратов с operation_type='return': {return_records}")
                        if return_records == 0:
                            logger.warning(f"WB KPI: ВНИМАНИЕ! Возвраты = 0 и нет записей с operation_type='return'. "
                                          f"Проверьте логику классификации операций.")
        
        # Дополнительная диагностика для валовой прибыли
        if total_for_pay < 0:
            logger.warning(f"WB KPI: ВНИМАНИЕ! Сумма 'К перечислению' отрицательная: {total_for_pay}. "
                         f"Это может указывать на проблему в данных или расчетах.")
        if total_cost > total_for_pay:
            logger.warning(f"WB KPI: ВНИМАНИЕ! Себестоимость ({total_cost}) больше суммы 'К перечислению' ({total_for_pay}). "
                         f"Валовая прибыль будет отрицательной.")

        # Добавляем расходы на рекламу из WBAdvertStats к общим расходам
        total_expenses += total_advertising_from_stats
        logger.info(f"WB KPI: Период {date_from} - {date_to}. "
                   f"Добавлены расходы на рекламу из WBAdvertStats: {total_advertising_from_stats}. "
                   f"Расходы за период: {total_expenses}")
        
        # Валовая прибыль = Выручка - Все расходы
        # Это самая простая и правильная формула
        gross_profit = total_revenue - total_expenses
        returns_percent = (total_returns / total_sales * 100) if total_sales > 0 else Decimal(0)

        result = {
            "sales": total_sales,
            "revenue": total_revenue,
            "cost": total_cost,
            "expenses": total_expenses,
            "gross_profit": gross_profit,
            "returns": total_returns,
            "returns_percent": returns_percent,
            "returns_quantity": total_quantity_returned,
            "advertising": total_advertising_from_stats,  # Расходы на рекламу из WBAdvertStats
        }
        
        # Сохраняем в кэш (TTL 10 минут)
        from app.utils.cache import cache_kpi
        date_from_str = date_from.isoformat() if hasattr(date_from, 'isoformat') else str(date_from)
        date_to_str = date_to.isoformat() if hasattr(date_to, 'isoformat') else str(date_to)
        # Конвертируем Decimal в строки для кэширования
        cache_data = {k: str(v) if isinstance(v, Decimal) else v for k, v in result.items()}
        cache_kpi(user_id, date_from_str, date_to_str, wb_account_id, delivery_type, cache_data, ttl=600)
        
        return result

    @staticmethod
    def analyze_sales_data(
        db: Session,
        user_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        wb_account_id: Optional[int] = None,
    ):
        """
        Детальный анализ данных о продажах для отладки

        Args:
            db: Сессия БД
            user_id: ID пользователя (None = все пользователи для админа)
            date_from: Дата начала
            date_to: Дата окончания
            wb_account_id: ID аккаунта WB

        Returns:
            SalesAnalysisResponse с детальной статистикой
        """
        import logging
        logger = logging.getLogger(__name__)

        # Строим запрос
        query = db.query(SalesData)

        if user_id:
            query = query.filter(SalesData.user_id == user_id)
        if wb_account_id:
            query = query.filter(SalesData.wb_account_id == wb_account_id)
        if date_from:
            query = query.filter(SalesData.sale_dt >= date_from)
        if date_to:
            query = query.filter(SalesData.sale_dt <= date_to)

        all_sales = query.all()
        logger.info(f"WB Analysis: Получено {len(all_sales)} записей для анализа")

        # 1. Summary
        summary = {
            "total_records": len(all_sales),
            "unique_by_srid": len(set(s.srid for s in all_sales if s.srid)),
            "date_range": {
                "min": min((s.sale_dt for s in all_sales)) if all_sales else None,
                "max": max((s.sale_dt for s in all_sales)) if all_sales else None,
            },
            "unique_nm_ids": len(set(s.nm_id for s in all_sales)),
            "total_amount": float(sum((s.price or 0) * s.quantity for s in all_sales)),
        }

        # 2. Operation types distribution
        op_types = {}
        for sale in all_sales:
            op_type = sale.operation_type or "unknown"
            if op_type not in op_types:
                op_types[op_type] = {"count": 0, "examples": []}
            op_types[op_type]["count"] += 1
            if len(op_types[op_type]["examples"]) < 5:
                op_types[op_type]["examples"].append({
                    "id": sale.id, "nm_id": sale.nm_id, "sale_dt": sale.sale_dt.isoformat(),
                    "price": float(sale.price), "quantity": sale.quantity,
                    "operation_type": op_type, "payment_reason": sale.payment_reason
                })

        # 3. Payment reason distribution
        payment_reason_dist = {}
        for sale in all_sales:
            pr = sale.payment_reason or "unknown"
            if pr not in payment_reason_dist:
                payment_reason_dist[pr] = 0
            payment_reason_dist[pr] += 1

        # 4. Quantity distribution
        quantity_dist = {"positive": 0, "negative": 0, "zero": 0, "examples": []}
        for sale in all_sales:
            if sale.quantity > 0:
                quantity_dist["positive"] += 1
            elif sale.quantity < 0:
                quantity_dist["negative"] += 1
            else:
                quantity_dist["zero"] += 1
            if len(quantity_dist["examples"]) < 10:
                quantity_dist["examples"].append({
                    "id": sale.id, "quantity": sale.quantity, "price": float(sale.price),
                    "nm_id": sale.nm_id, "sale_dt": sale.sale_dt.isoformat()
                })

        # 5. Price/Quantity combinations
        price_qty = {}
        for sale in all_sales:
            sale_price = float(sale.price or 0)
            qty = sale.quantity
            key = f"price_{sale_price}_qty_{qty}"
            if key not in price_qty:
                price_qty[key] = 0
            price_qty[key] += 1

        # 6. Expenses distribution
        expenses_dist = {}
        for sale in all_sales:
            has_commission = (sale.commission or 0) != 0
            has_logistics = (sale.logistics or 0) != 0
            has_storage = (sale.storage_fee or 0) != 0
            has_penalty = (sale.penalty or 0) != 0

            if has_commission:
                expenses_dist["has_commission"] = expenses_dist.get("has_commission", 0) + 1
            if has_logistics:
                expenses_dist["has_logistics"] = expenses_dist.get("has_logistics", 0) + 1
            if has_storage:
                expenses_dist["has_storage"] = expenses_dist.get("has_storage", 0) + 1
            if has_penalty:
                expenses_dist["has_penalty"] = expenses_dist.get("has_penalty", 0) + 1

        # 7. Delivery type distribution
        delivery_dist = {}
        for sale in all_sales:
            dt = sale.delivery_type or "NULL"
            if dt not in delivery_dist:
                delivery_dist[dt] = 0
            delivery_dist[dt] += 1

        # 8. Duplication analysis
        srid_groups = {}
        for sale in all_sales:
            if sale.srid:
                if sale.srid not in srid_groups:
                    srid_groups[sale.srid] = []
                srid_groups[sale.srid].append(sale)

        dup_analysis = {
            "by_srid": {
                "total_groups": len(srid_groups),
                "total_records": len(all_sales),
                "duplicate_records": len(all_sales) - len(srid_groups),
            }
        }

        # 9. Date distribution
        date_dist = {}
        for sale in all_sales:
            dt_str = sale.sale_dt.isoformat()
            if dt_str not in date_dist:
                date_dist[dt_str] = 0
            date_dist[dt_str] += 1

        # 10. Examples by category
        examples_by_cat = {
            "sale": [],
            "return": [],
            "logistics_delivery": [],
            "logistics_return": [],
            "reimbursement": [],
            "other": []
        }

        for sale in all_sales:
            op_type = sale.operation_type or "other"
            if op_type in examples_by_cat and len(examples_by_cat[op_type]) < 5:
                examples_by_cat[op_type].append({
                    "id": sale.id, "nm_id": sale.nm_id, "sale_dt": sale.sale_dt.isoformat(),
                    "price": float(sale.price), "quantity": sale.quantity,
                    "payment_reason": sale.payment_reason, "document_type": sale.document_type,
                    "srid": sale.srid
                })

        logger.info(f"WB Analysis завершен. Всего записей: {len(all_sales)}")

        return {
            "summary": summary,
            "operation_types_distribution": op_types,
            "payment_reason_distribution": payment_reason_dist,
            "quantity_distribution": quantity_dist,
            "price_quantity_combinations": price_qty,
            "expenses_distribution": expenses_dist,
            "delivery_type_distribution": delivery_dist,
            "duplication_analysis": dup_analysis,
            "financial_fields_analysis": {},
            "date_distribution": date_dist,
            "examples_by_category": examples_by_cat,
        }



