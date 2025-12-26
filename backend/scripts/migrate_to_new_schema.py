"""
Скрипт миграции данных из старых таблиц в новые
Миграция wb_accounts → shops
Миграция sales_data → wb_sales_report (если возможно)
"""
import sys
import os
from pathlib import Path

# Добавляем путь к приложению
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.wb_account import WBAccount
from app.models.shop import Shop
from app.models.sales_data import SalesData
from app.models.wb_sales_report import WBSalesReport
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate_wb_accounts_to_shops(db: Session):
    """
    Миграция данных из wb_accounts в shops
    
    Args:
        db: Сессия БД
    """
    logger.info("Начинаем миграцию wb_accounts → shops")
    
    wb_accounts = db.query(WBAccount).all()
    logger.info(f"Найдено {len(wb_accounts)} аккаунтов для миграции")
    
    migrated_count = 0
    skipped_count = 0
    
    for account in wb_accounts:
        # Проверяем, не существует ли уже магазин для этого аккаунта
        existing_shop = db.query(Shop).filter(
            Shop.user_id == account.user_id,
            Shop.api_key == account.api_key
        ).first()
        
        if existing_shop:
            logger.info(f"Магазин для аккаунта {account.id} уже существует, пропускаем")
            skipped_count += 1
            continue
        
        # Создаем новый магазин
        shop = Shop(
            user_id=account.user_id,
            name=f"Магазин {account.id}",  # Используем ID как имя по умолчанию
            api_key=account.api_key,
            is_active=account.is_active,
            last_sync_at=account.last_sync_at,
            created_at=account.created_at,
            updated_at=account.updated_at,
        )
        
        db.add(shop)
        migrated_count += 1
        logger.info(f"Мигрирован аккаунт {account.id} → магазин (user_id: {account.user_id})")
    
    db.commit()
    logger.info(f"Миграция завершена: {migrated_count} создано, {skipped_count} пропущено")
    
    return migrated_count, skipped_count


def validate_migration(db: Session):
    """
    Валидация целостности данных после миграции
    
    Args:
        db: Сессия БД
    """
    logger.info("Проверка целостности данных...")
    
    wb_accounts_count = db.query(WBAccount).count()
    shops_count = db.query(Shop).count()
    
    logger.info(f"Количество wb_accounts: {wb_accounts_count}")
    logger.info(f"Количество shops: {shops_count}")
    
    # Проверяем, что у каждого пользователя с аккаунтами есть хотя бы один магазин
    from app.models.user import User
    users_with_accounts = db.query(User).join(WBAccount).distinct().all()
    users_with_shops = db.query(User).join(Shop).distinct().all()
    
    missing_shops = []
    for user in users_with_accounts:
        if user not in users_with_shops:
            missing_shops.append(user.id)
    
    if missing_shops:
        logger.warning(f"Пользователи без магазинов: {missing_shops}")
    else:
        logger.info("Все пользователи с аккаунтами имеют магазины")
    
    return len(missing_shops) == 0


def main():
    """Основная функция миграции"""
    db = SessionLocal()
    try:
        logger.info("=" * 60)
        logger.info("Начало миграции данных в новую схему")
        logger.info("=" * 60)
        
        # Миграция аккаунтов в магазины
        migrated, skipped = migrate_wb_accounts_to_shops(db)
        
        # Валидация
        is_valid = validate_migration(db)
        
        logger.info("=" * 60)
        logger.info("Миграция завершена")
        logger.info(f"Результат: {migrated} мигрировано, {skipped} пропущено")
        logger.info(f"Валидация: {'ПРОЙДЕНА' if is_valid else 'ОШИБКИ ОБНАРУЖЕНЫ'}")
        logger.info("=" * 60)
        
        if not is_valid:
            logger.error("Обнаружены проблемы при валидации. Проверьте данные вручную.")
            return 1
        
        return 0
        
    except Exception as e:
        logger.error(f"Ошибка при миграции: {e}", exc_info=True)
        db.rollback()
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)




