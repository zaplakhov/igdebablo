"""
Сервис для синхронизации рекламных расходов из Adv API Wildberries
"""
from sqlalchemy.orm import Session
from datetime import date, datetime, timedelta
from typing import Dict, List
from decimal import Decimal
import logging

from app.models.wb_advert_stats import WBAdvertStats
from app.models.wb_account import WBAccount
from app.services.wb_client import WildberriesClient
from app.utils.encryption import decrypt_token

logger = logging.getLogger(__name__)


class AdvertisingSyncService:
    """Сервис для синхронизации рекламных расходов"""

    ADV_MAX_RANGE_DAYS = 30
    CTR_QUANT = Decimal("0.0001")
    CTR_ABS_LIMIT = Decimal("1000000")

    @staticmethod
    async def sync_advertising_expenses(
        db: Session,
        wb_account: WBAccount,
        date_from: date,
        date_to: date,
    ) -> Dict[str, object]:
        """
        Синхронизация рекламных расходов из Adv API и связывание с продажами
        
        Args:
            db: Сессия БД
            wb_account: Аккаунт WB
            date_from: Дата начала периода
            date_to: Дата окончания периода
            
        Returns:
            Словарь со статистикой: {
                "campaigns_found": int,
                "stats_records": int,
                "records_saved": int,
                "records_created": int,
                "records_updated": int,
                "total_advertising": Decimal
            }
        """
        if date_from > date_to:
            logger.warning(
                "Adv Sync: Некорректный диапазон дат: %s - %s",
                date_from,
                date_to,
            )
            return {
                "campaigns_found": 0,
                "stats_records": 0,
                "records_saved": 0,
                "records_created": 0,
                "records_updated": 0,
                "records_deleted": 0,
                "total_advertising": Decimal(0),
            }

        # В Adv API есть ограничение на диапазон fullstats (до ~31 дня).
        # Чтобы не получать 400 "max date range 31 days", автоматически делим период на чанки.
        total_days = (date_to - date_from).days
        if total_days > AdvertisingSyncService.ADV_MAX_RANGE_DAYS:
            logger.info(
                "Adv Sync: Период %s - %s превышает лимит Adv API, запускаем чанки по %s дней",
                date_from,
                date_to,
                AdvertisingSyncService.ADV_MAX_RANGE_DAYS,
            )

            total_stats = {
                "campaigns_found": 0,
                "stats_records": 0,
                "records_saved": 0,
                "records_created": 0,
                "records_updated": 0,
                "records_deleted": 0,
                "total_advertising": Decimal(0),
            }

            current_date = date_from
            chunk_index = 1

            while current_date <= date_to:
                chunk_end = min(
                    current_date + timedelta(days=AdvertisingSyncService.ADV_MAX_RANGE_DAYS),
                    date_to,
                )
                logger.info(
                    "Adv Sync: Чанк %s: %s - %s",
                    chunk_index,
                    current_date,
                    chunk_end,
                )

                chunk_stats = await AdvertisingSyncService.sync_advertising_expenses(
                    db=db,
                    wb_account=wb_account,
                    date_from=current_date,
                    date_to=chunk_end,
                )

                total_stats["campaigns_found"] = max(
                    total_stats["campaigns_found"],
                    int(chunk_stats.get("campaigns_found") or 0),
                )
                total_stats["stats_records"] += int(chunk_stats.get("stats_records") or 0)
                total_stats["records_saved"] += int(chunk_stats.get("records_saved") or 0)
                total_stats["records_created"] += int(chunk_stats.get("records_created") or 0)
                total_stats["records_updated"] += int(chunk_stats.get("records_updated") or 0)
                total_stats["records_deleted"] += int(chunk_stats.get("records_deleted") or 0)
                total_stats["total_advertising"] += Decimal(str(chunk_stats.get("total_advertising") or 0))

                current_date = chunk_end + timedelta(days=1)
                chunk_index += 1

            return total_stats

        # Расшифровываем API ключ
        decrypted_api_key = decrypt_token(wb_account.api_key)
        
        stats = {
            "campaigns_found": 0,
            "stats_records": 0,
            "records_saved": 0,
            "records_created": 0,
            "records_updated": 0,
            "records_deleted": 0,
            "total_advertising": Decimal(0),
        }
        
        try:
            async with WildberriesClient(decrypted_api_key) as client:
                # 1. Получаем список всех рекламных кампаний (без параметров даты)
                # С обработкой rate limiting (429 Too Many Requests)
                logger.info(f"Adv Sync: Получение списка всех кампаний")
                max_retries = 5
                retry_delay = 60  # Начальная задержка 60 секунд
                
                campaigns = []
                for attempt in range(max_retries):
                    try:
                        campaigns = await client.get_advertising_campaigns()
                        break  # Успешно получили данные
                    except Exception as e:
                        error_str = str(e)
                        if "429" in error_str or "too many requests" in error_str.lower():
                            if attempt < max_retries - 1:
                                wait_time = retry_delay * (2 ** attempt)  # Экспоненциальная задержка
                                wait_time = min(wait_time, 300)  # Максимум 5 минут
                                logger.warning(
                                    f"Adv Sync: Rate limit (429), попытка {attempt + 1}/{max_retries}, "
                                    f"ожидание {wait_time} сек..."
                                )
                                import time
                                time.sleep(wait_time)
                                continue
                            else:
                                logger.error(f"Adv Sync: Превышено количество попыток из-за rate limit")
                                return stats
                        else:
                            # Другая ошибка - пробрасываем дальше
                            raise
                
                if not campaigns:
                    logger.info(
                        f"Adv Sync: Кампании не найдены. "
                        f"Возможные причины: "
                        f"1) У аккаунта нет активных рекламных кампаний (нормально), "
                        f"2) Токен не имеет доступа к Adv API"
                    )
                    return stats
                
                stats["campaigns_found"] = len(campaigns)
                logger.info(f"Adv Sync: Найдено {len(campaigns)} кампаний")
                
                # 2. Извлекаем ID кампаний
                campaign_ids = []
                for campaign in campaigns:
                    # Пробуем разные варианты ключей для ID
                    campaign_id = (
                        campaign.get("advertId") or
                        campaign.get("advert_id") or
                        campaign.get("id") or
                        campaign.get("campaignId") or
                        campaign.get("campaign_id")
                    )
                    if campaign_id:
                        try:
                            campaign_ids.append(int(campaign_id))
                        except (ValueError, TypeError):
                            logger.warning(f"Adv Sync: Не удалось преобразовать ID кампании в число: {campaign_id}")
                
                if not campaign_ids:
                    logger.warning("Adv Sync: Не удалось извлечь ID кампаний")
                    return stats
                
                logger.info(f"Adv Sync: Извлечено {len(campaign_ids)} ID кампаний")
                
                # 3. Получаем статистику по кампаниям
                # С обработкой rate limiting (429 Too Many Requests)
                logger.info(f"Adv Sync: Получение статистики по {len(campaign_ids)} кампаниям")
                advertising_stats = []
                max_retries = 5
                retry_delay = 60
                
                for attempt in range(max_retries):
                    try:
                        advertising_stats = await client.get_advertising_stats(
                            campaign_ids,
                            date_from.isoformat(),
                            date_to.isoformat()
                        )
                        break  # Успешно получили данные
                    except Exception as e:
                        error_str = str(e)
                        if "429" in error_str or "too many requests" in error_str.lower():
                            if attempt < max_retries - 1:
                                wait_time = retry_delay * (2 ** attempt)  # Экспоненциальная задержка
                                wait_time = min(wait_time, 300)  # Максимум 5 минут
                                logger.warning(
                                    f"Adv Sync: Rate limit (429) при получении статистики, "
                                    f"попытка {attempt + 1}/{max_retries}, ожидание {wait_time} сек..."
                                )
                                import time
                                time.sleep(wait_time)
                                continue
                            else:
                                logger.error(f"Adv Sync: Превышено количество попыток из-за rate limit")
                                return stats
                        elif "400" in error_str and ("no companies with correct intervals" in error_str.lower() or "invalid params" in error_str.lower()):
                            # Ошибка 400 "no companies with correct intervals" - это нормально, если для кампаний нет данных за период
                            logger.info(
                                f"Adv Sync: Нет данных о рекламе за период {date_from} - {date_to}. "
                                f"Это нормально, если кампании не были активны в этот период."
                            )
                            # Возвращаем пустую статистику - это не ошибка
                            return stats
                        else:
                            # Другая ошибка - пробрасываем дальше
                            raise
                
                if not advertising_stats:
                    logger.info("Adv Sync: Статистика по кампаниям не найдена")
                    return stats
                
                stats["stats_records"] = len(advertising_stats)
                logger.info(f"Adv Sync: Получено {len(advertising_stats)} записей статистики")
                
                # 4. Сохраняем статистику в таблицу WBAdvertStats
                save_stats = await AdvertisingSyncService._save_advertising_stats(
                    db=db,
                    wb_account=wb_account,
                    advertising_stats=advertising_stats,
                    campaigns=campaigns,
                    date_from=date_from,
                    date_to=date_to,
                    stats=stats
                )
                
                stats.update(save_stats)
                logger.info(
                    "Adv Sync: Записано рекламной статистики: всего=%s, создано=%s, обновлено=%s",
                    save_stats["records_saved"],
                    save_stats["records_created"],
                    save_stats["records_updated"],
                )
                
        except Exception as e:
            logger.error(f"Adv Sync: Ошибка при синхронизации рекламных расходов: {e}", exc_info=True)
            raise
        
        return stats

    @staticmethod
    async def _save_advertising_stats(
        db: Session,
        wb_account: WBAccount,
        advertising_stats: List[Dict],
        campaigns: List[Dict],
        date_from: date,
        date_to: date,
        stats: Dict,
    ) -> Dict[str, int]:
        """
        Сохранение рекламной статистики в таблицу WBAdvertStats
        
        Парсит вложенную структуру ответа: campaign -> days -> apps -> nmId, spend, views, clicks, ctr
        
        Args:
            db: Сессия БД
            wb_account: Аккаунт WB
            advertising_stats: Список статистики по кампаниям из API
            campaigns: Список кампаний для получения названий
            date_from: Дата начала периода
            date_to: Дата окончания периода
            stats: Словарь для статистики (обновляется внутри)
            
        Returns:
            Статистика записи: всего записано, создано, обновлено
        """
        created_count = 0
        updated_count = 0
        deleted_count = 0
        
        # Создаем словарь для быстрого поиска названий кампаний
        campaign_names = {}
        for campaign in campaigns:
            advert_id = (
                campaign.get("advertId") or
                campaign.get("advert_id") or
                campaign.get("id")
            )
            campaign_name = (
                campaign.get("name") or
                campaign.get("campaignName") or
                campaign.get("campaign_name") or
                f"Кампания {advert_id}"
            )
            if advert_id:
                campaign_names[int(advert_id)] = campaign_name
        
        records_by_key = {}

        def _to_int(value, default: int = 0) -> int:
            try:
                return int(value or default)
            except (TypeError, ValueError):
                return default

        def _to_decimal(value) -> Decimal:
            try:
                return Decimal(str(value or 0))
            except Exception:
                return Decimal(0)

        def _to_ctr(value) -> Decimal | None:
            if value in (None, ""):
                return None

            ctr_value = _to_decimal(value)
            if abs(ctr_value) >= AdvertisingSyncService.CTR_ABS_LIMIT:
                logger.warning("Adv Sync: CTR слишком большой для сохранения, значение пропущено: %s", value)
                return None

            return ctr_value.quantize(AdvertisingSyncService.CTR_QUANT)

        def _append_record(
            *,
            advert_id: int,
            campaign_name: str,
            stat_date: date,
            nm_id,
            views,
            clicks,
            ctr,
            spend,
        ) -> None:
            spend_value = _to_decimal(spend)
            if spend_value <= 0:
                return

            try:
                normalized_nm_id = int(nm_id) if nm_id not in (None, "") else None
            except (TypeError, ValueError):
                normalized_nm_id = None

            record = {
                "user_id": wb_account.user_id,
                "wb_account_id": wb_account.id,
                "advert_id": advert_id,
                "campaign_name": campaign_name,
                "date": stat_date,
                "nm_id": normalized_nm_id,
                "views": _to_int(views),
                "clicks": _to_int(clicks),
                "ctr": _to_ctr(ctr),
                "spend": spend_value,
            }

            key = (
                record["user_id"],
                record["wb_account_id"],
                record["advert_id"],
                record["date"],
                record["nm_id"],
            )
            existing_record = records_by_key.get(key)
            if existing_record:
                existing_record["views"] += record["views"]
                existing_record["clicks"] += record["clicks"]
                existing_record["spend"] += record["spend"]
                existing_record["campaign_name"] = record["campaign_name"]
                if existing_record["views"] > 0:
                    existing_record["ctr"] = (
                        Decimal(existing_record["clicks"]) / Decimal(existing_record["views"]) * Decimal(100)
                    ).quantize(AdvertisingSyncService.CTR_QUANT)
            else:
                records_by_key[key] = record

            stats["total_advertising"] += spend_value
        
        # Парсим вложенную структуру: campaign -> days -> apps -> nm.
        for campaign_stat in advertising_stats:
            # Извлекаем ID кампании
            advert_id = (
                campaign_stat.get("advertId") or
                campaign_stat.get("advert_id") or
                campaign_stat.get("id")
            )
            
            if not advert_id:
                logger.warning(f"Adv Sync: Пропущена запись статистики без advert_id: {campaign_stat}")
                continue
            
            try:
                advert_id = int(advert_id)
            except (ValueError, TypeError):
                logger.warning(f"Adv Sync: Не удалось преобразовать advert_id в число: {advert_id}")
                continue
            
            campaign_name = campaign_names.get(advert_id, f"Кампания {advert_id}")
            
            # Обрабатываем дни (days)
            days = campaign_stat.get("days") or campaign_stat.get("Days") or []
            
            for day_stat in days:
                # Извлекаем дату
                date_str = day_stat.get("date") or day_stat.get("Date") or ""
                
                if not date_str:
                    continue
                
                try:
                    # Парсим дату (может быть в формате ISO с временем)
                    if "T" in date_str:
                        stat_date = datetime.fromisoformat(date_str.replace("Z", "+00:00")).date()
                    else:
                        stat_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                    
                    # Проверяем, что дата попадает в период
                    if not (date_from <= stat_date <= date_to):
                        continue
                except (ValueError, TypeError) as e:
                    logger.warning(f"Adv Sync: Не удалось распарсить дату {date_str}: {e}")
                    continue
                
                # Обрабатываем приложения/артикулы (apps)
                apps = day_stat.get("apps") or day_stat.get("Apps") or []
                
                if apps:
                    # Есть разбивка по артикулам
                    for app in apps:
                        nm_rows = (
                            app.get("nm")
                            or app.get("nms")
                            or app.get("Nm")
                            or app.get("Nms")
                            or []
                        )

                        if nm_rows:
                            for nm_row in nm_rows:
                                _append_record(
                                    advert_id=advert_id,
                                    campaign_name=campaign_name,
                                    stat_date=stat_date,
                                    nm_id=nm_row.get("nmId") or nm_row.get("nm_id") or nm_row.get("nmID"),
                                    views=nm_row.get("views") or nm_row.get("Views") or app.get("views") or app.get("Views"),
                                    clicks=nm_row.get("clicks") or nm_row.get("Clicks") or app.get("clicks") or app.get("Clicks"),
                                    ctr=nm_row.get("ctr") or nm_row.get("CTR") or app.get("ctr") or app.get("CTR"),
                                    spend=(
                                        nm_row.get("spend")
                                        or nm_row.get("Spend")
                                        or nm_row.get("sum")
                                        or nm_row.get("Sum")
                                    ),
                                )
                        else:
                            _append_record(
                                advert_id=advert_id,
                                campaign_name=campaign_name,
                                stat_date=stat_date,
                                nm_id=app.get("nmId") or app.get("nm_id") or app.get("nmID"),
                                views=app.get("views") or app.get("Views"),
                                clicks=app.get("clicks") or app.get("Clicks"),
                                ctr=app.get("ctr") or app.get("CTR"),
                                spend=(
                                    app.get("spend")
                                    or app.get("Spend")
                                    or app.get("sum")
                                    or app.get("Sum")
                                ),
                            )
                else:
                    # Нет разбивки по артикулам - общие расходы на кампанию за день
                    _append_record(
                        advert_id=advert_id,
                        campaign_name=campaign_name,
                        stat_date=stat_date,
                        nm_id=None,
                        views=day_stat.get("views") or day_stat.get("Views"),
                        clicks=day_stat.get("clicks") or day_stat.get("Clicks"),
                        ctr=day_stat.get("ctr") or day_stat.get("CTR"),
                        spend=(
                            day_stat.get("spend")
                            or day_stat.get("Spend")
                            or day_stat.get("sum")
                            or day_stat.get("Sum")
                        ),
                    )
        
        records_to_insert = list(records_by_key.values())

        deleted_count = db.query(WBAdvertStats).filter(
            WBAdvertStats.user_id == wb_account.user_id,
            WBAdvertStats.wb_account_id == wb_account.id,
            WBAdvertStats.date >= date_from,
            WBAdvertStats.date <= date_to,
        ).delete(synchronize_session=False)

        # Сохраняем записи в БД
        if records_to_insert:
            logger.info(f"Adv Sync: Подготовлено {len(records_to_insert)} записей для сохранения")
            
            # Вставляем записи по одной для простоты (можно оптимизировать позже)
            for record in records_to_insert:
                # Проверяем существующую запись
                existing = db.query(WBAdvertStats).filter(
                    WBAdvertStats.user_id == record["user_id"],
                    WBAdvertStats.wb_account_id == record["wb_account_id"],
                    WBAdvertStats.advert_id == record["advert_id"],
                    WBAdvertStats.date == record["date"],
                    WBAdvertStats.nm_id == record["nm_id"]
                ).first()
                
                if existing:
                    # Обновляем существующую запись
                    existing.spend = record["spend"]
                    existing.views = record["views"]
                    existing.clicks = record["clicks"]
                    existing.ctr = record["ctr"]
                    existing.campaign_name = record["campaign_name"]
                    updated_count += 1
                else:
                    # Создаем новую запись
                    new_record = WBAdvertStats(**record)
                    db.add(new_record)
                    created_count += 1

        db.commit()
        logger.info(
            "Adv Sync: Записано %s записей рекламной статистики (удалено=%s, создано=%s, обновлено=%s)",
            created_count + updated_count,
            deleted_count,
            created_count,
            updated_count,
        )
        
        return {
            "records_saved": created_count + updated_count,
            "records_created": created_count,
            "records_updated": updated_count,
            "records_deleted": deleted_count,
        }
