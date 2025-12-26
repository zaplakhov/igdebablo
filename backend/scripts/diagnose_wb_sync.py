"""
Скрипт для диагностики проблемы синхронизации данных WB
"""
import sys
import asyncio
from datetime import date, timedelta
from sqlalchemy.orm import Session

# Добавляем путь к модулям приложения
sys.path.insert(0, str(__file__).replace('/scripts/diagnose_wb_sync.py', ''))

from app.database import SessionLocal
from app.models.user import User
from app.models.wb_account import WBAccount
from app.models.sales_data import SalesData
from app.services.wb_service import WBService
from app.services.wb_client import WildberriesClient
from app.utils.encryption import decrypt_token


async def diagnose_user_wb_sync(user_email: str):
    """Диагностика проблемы синхронизации для пользователя"""
    db = SessionLocal()
    
    try:
        # Находим пользователя
        user = db.query(User).filter(User.email == user_email).first()
        if not user:
            print(f"❌ Пользователь с email {user_email} не найден")
            return
        
        print(f"✅ Пользователь найден: ID={user.id}, email={user.email}, активен={user.is_active}")
        print()
        
        # Проверяем WB аккаунты
        wb_accounts = db.query(WBAccount).filter(WBAccount.user_id == user.id).all()
        if not wb_accounts:
            print(f"❌ У пользователя нет подключенных аккаунтов WB")
            return
        
        print(f"📊 Найдено аккаунтов WB: {len(wb_accounts)}")
        print()
        
        for account in wb_accounts:
            print(f"🔍 Аккаунт WB ID={account.id}:")
            print(f"   - Seller ID: {account.seller_id}")
            print(f"   - Активен: {account.is_active}")
            print(f"   - Создан: {account.created_at}")
            print(f"   - Последняя синхронизация: {account.last_sync_at}")
            
            # Проверяем количество данных о продажах
            sales_count = db.query(SalesData).filter(
                SalesData.wb_account_id == account.id
            ).count()
            print(f"   - Записей о продажах в БД: {sales_count}")
            
            # Проверяем валидность токена
            try:
                decrypted_key = decrypt_token(account.api_key)
                print(f"   - Токен успешно расшифрован")
                
                # Пробуем подключиться к API
                print(f"   - Проверка подключения к WB API...")
                client = WildberriesClient(decrypted_key)
                try:
                    ping_result = await client.ping()
                    print(f"   ✅ Подключение к API успешно: {ping_result}")
                except Exception as e:
                    print(f"   ❌ Ошибка подключения к API: {e}")
                finally:
                    await client.close()
                
                # Пробуем получить данные о продажах
                print(f"   - Попытка получить данные о продажах...")
                date_to = date.today()
                date_from = date_to - timedelta(days=7)
                
                try:
                    async with WildberriesClient(decrypted_key) as client:
                        sales = await client.get_sales(
                            date_from.isoformat(),
                            date_to.isoformat()
                        )
                        print(f"   ✅ Получено записей из API: {len(sales)}")
                        if sales:
                            print(f"   - Пример первой записи: {list(sales[0].keys())}")
                except Exception as e:
                    print(f"   ❌ Ошибка при получении данных: {e}")
                    import traceback
                    print(f"   - Детали ошибки:")
                    traceback.print_exc()
                
                # Пробуем выполнить синхронизацию
                print(f"   - Попытка синхронизации данных...")
                try:
                    count = await WBService.sync_sales_data(
                        db, account.id, date_from, date_to
                    )
                    print(f"   ✅ Синхронизация успешна: добавлено {count} записей")
                    
                    # Обновляем данные из БД
                    db.refresh(account)
                    print(f"   - Новая дата последней синхронизации: {account.last_sync_at}")
                except Exception as e:
                    print(f"   ❌ Ошибка синхронизации: {e}")
                    import traceback
                    print(f"   - Детали ошибки:")
                    traceback.print_exc()
                
            except Exception as e:
                print(f"   ❌ Ошибка при работе с токеном: {e}")
                import traceback
                traceback.print_exc()
            
            print()
        
    finally:
        db.close()


if __name__ == "__main__":
    user_email = "andrey-nch@yandex.ru"
    if len(sys.argv) > 1:
        user_email = sys.argv[1]
    
    print(f"🔍 Диагностика синхронизации WB для пользователя: {user_email}")
    print("=" * 60)
    print()
    
    asyncio.run(diagnose_user_wb_sync(user_email))




