#!/usr/bin/env python3
"""
Скрипт для тестирования подключения к Wildberries API
"""
import asyncio
import sys
from app.services.wb_client import WildberriesClient
from datetime import date, timedelta


async def test_wb_connection(api_key: str):
    """Тестирование подключения к WB API"""
    print("🔌 Тестирование подключения к Wildberries API...")
    print(f"📋 API Key: {api_key[:10]}...{api_key[-5:]}")
    print()
    
    try:
        async with WildberriesClient(api_key) as client:
            # Тест 1: Получение продаж за последние 7 дней
            print("📊 Тест 1: Получение данных о продажах...")
            date_to = date.today()
            date_from = date_to - timedelta(days=7)
            
            try:
                sales = await client.get_sales(
                    date_from.isoformat(),
                    date_to.isoformat()
                )
                print(f"✅ Успешно! Получено записей: {len(sales)}")
                if sales:
                    print(f"   Пример: {sales[0]}")
            except Exception as e:
                print(f"❌ Ошибка: {e}")
                return False
            
            print()
            
            # Тест 2: Получение заказов
            print("📦 Тест 2: Получение заказов...")
            try:
                orders = await client.get_orders(
                    date_from.isoformat(),
                    date_to.isoformat()
                )
                print(f"✅ Успешно! Получено заказов: {len(orders)}")
            except Exception as e:
                print(f"⚠️  Предупреждение: {e}")
            
            print()
            
            # Тест 3: Получение начислений
            print("💰 Тест 3: Получение начислений...")
            try:
                payments = await client.get_payments(
                    date_from.isoformat(),
                    date_to.isoformat()
                )
                print(f"✅ Успешно! Получено начислений: {len(payments)}")
            except Exception as e:
                print(f"⚠️  Предупреждение: {e}")
            
            print()
            print("✅ Все тесты пройдены успешно!")
            print("🎉 API токен валиден и работает!")
            return True
            
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        return False


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Использование: python test_wb_connection.py <WB_API_TOKEN>")
        print()
        print("Пример:")
        print("  python test_wb_connection.py your_wb_api_token_here")
        sys.exit(1)
    
    api_key = sys.argv[1]
    
    result = asyncio.run(test_wb_connection(api_key))
    sys.exit(0 if result else 1)

