#!/usr/bin/env python3
"""
Скрипт для синхронизации только рекламных расходов без полной синхронизации продаж
"""
import sys
import asyncio
from datetime import date, timedelta
import argparse
import time
sys.path.insert(0, 'backend')

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models.wb_account import WBAccount
from app.services.advertising_sync_service import AdvertisingSyncService

async def sync_advertising(wb_account_id: int = None, date_from: str = None, date_to: str = None):
    """Синхронизация рекламных расходов"""
    
    # Создаем сессию БД
    db = sessionmaker(bind=create_engine(settings.DATABASE_URL))()
    
    try:
        # Получаем аккаунт WB
        if wb_account_id:
            wb_account = db.query(WBAccount).filter(WBAccount.id == wb_account_id).first()
        else:
            # Берем первый активный аккаунт
            wb_account = db.query(WBAccount).filter(
                WBAccount.user_id == 1,
                WBAccount.is_active == True
            ).first()
        
        if not wb_account:
            print("❌ Аккаунт WB не найден")
            return
        
        # Определяем период
        if date_to:
            end_date = date.fromisoformat(date_to)
        else:
            end_date = date.today()
        
        if date_from:
            start_date = date.fromisoformat(date_from)
        else:
            # По умолчанию синхронизируем с начала доступности данных WB (как для продаж)
            from app.tasks.wb_history_sync import WB_DATA_AVAILABLE_FROM
            start_date = WB_DATA_AVAILABLE_FROM
        
        print("=" * 80)
        print("Синхронизация рекламных расходов")
        print("=" * 80)
        print(f"Аккаунт WB: ID={wb_account.id}, seller_id={wb_account.seller_id}")
        print(f"Период: {start_date} - {end_date}")
        print()
        
        # Выполняем синхронизацию по чанкам (как для продаж)
        # Разбиваем период на чанки по 30 дней для избежания проблем с API
        print("Выполнение синхронизации по чанкам...")
        print()
        
        chunk_size = 30
        current_date = start_date
        total_stats = {
            "campaigns_found": 0,
            "stats_records": 0,
            "records_saved": 0,
            "total_advertising": 0,
        }
        
        chunk_index = 0
        total_chunks = ((end_date - start_date).days // chunk_size) + 1
        backoff_delay = 60  # Начальная задержка при rate limit
        
        while current_date <= end_date:
            chunk_end = min(current_date + timedelta(days=chunk_size), end_date)
            chunk_index += 1
            
            print(f"Чанк {chunk_index}/{total_chunks}: {current_date} - {chunk_end}")
            
            try:
                stats = await AdvertisingSyncService.sync_advertising_expenses(
                    db=db,
                    wb_account=wb_account,
                    date_from=current_date,
                    date_to=chunk_end,
                )
                
                # Суммируем статистику
                total_stats["campaigns_found"] = max(
                    total_stats["campaigns_found"],
                    stats["campaigns_found"]
                )
                total_stats["stats_records"] += stats["stats_records"]
                total_stats["records_saved"] += stats["records_saved"]
                total_stats["total_advertising"] += float(stats["total_advertising"])
                
                if stats['campaigns_found'] == 0:
                    print(f"  ⚠️  Кампаний не найдено")
                else:
                    print(f"  Кампаний: {stats['campaigns_found']}, "
                          f"записей: {stats['stats_records']}, "
                          f"сохранено: {stats['records_saved']}, "
                          f"сумма: {stats['total_advertising']:,.2f} руб.")
                print()
                
                # Задержка между чанками (как в синхронизации продаж - 60 секунд)
                time.sleep(60)
                backoff_delay = 60  # Сбрасываем задержку при успехе
                
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "too many requests" in error_str.lower():
                    print(f"  ⚠️  Rate limit (429), ожидание {backoff_delay} секунд...")
                    time.sleep(backoff_delay)
                    # Увеличиваем задержку для следующей попытки (экспоненциальная)
                    backoff_delay = min(backoff_delay * 2, 300)  # Максимум 5 минут
                    # Повторяем попытку для этого чанка
                    chunk_index -= 1
                    current_date = current_date - timedelta(days=chunk_size)
                elif "400" in error_str and ("no companies with correct intervals" in error_str.lower() or "invalid params" in error_str.lower()):
                    # Это нормально - для кампаний нет данных за этот период
                    print(f"  ℹ️  Нет данных о рекламе за период {current_date} - {chunk_end} (кампании не были активны)")
                    # Продолжаем с следующим чанком
                else:
                    print(f"  ⚠️  Ошибка: {e}")
                print()
            
            current_date = chunk_end + timedelta(days=1)
        
        stats = total_stats
        
        print()
        print("=" * 80)
        print("Итоговые результаты синхронизации:")
        print("=" * 80)
        print(f"Кампаний найдено: {stats['campaigns_found']}")
        print(f"Записей статистики: {stats['stats_records']}")
        print(f"Записей сохранено: {stats['records_saved']}")
        print(f"Сумма рекламы: {stats['total_advertising']:,.2f} руб.")
        print("=" * 80)
        
        if stats['records_saved'] > 0:
            print("✅ Синхронизация выполнена успешно!")
        elif stats['campaigns_found'] == 0:
            print("⚠️  Кампании не найдены по всем чанкам")
            print()
            print("Возможные причины:")
            print("  1. У аккаунта нет активных рекламных кампаний за указанный период")
            print("  2. Эндпоинт /adv/v1/upd требует другой формат параметров (не документирован в WB API)")
            print("  3. Требуется другой эндпоинт для получения списка кампаний")
            print()
            print("Примечание: Поле supplier_promo из основного API отчетов всегда равно 0,")
            print("поэтому для получения данных о рекламе требуется Adv API.")
            print("Если у вас есть активные рекламные кампании, но они не синхронизируются,")
            print("возможно, требуется уточнить формат параметров в документации WB API.")
        else:
            print("⚠️  Синхронизация выполнена, но записи не обновлены")
            print("   (возможно, нет данных о рекламе за указанный период)")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Синхронизация рекламных расходов из Adv API")
    parser.add_argument("--account-id", type=int, help="ID аккаунта WB")
    parser.add_argument("--date-from", type=str, help="Дата начала периода (YYYY-MM-DD)")
    parser.add_argument("--date-to", type=str, help="Дата окончания периода (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    asyncio.run(sync_advertising(
        wb_account_id=args.account_id,
        date_from=args.date_from,
        date_to=args.date_to
    ))
