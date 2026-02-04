#!/usr/bin/env python3
"""
Скрипт для мониторинга прогресса синхронизации в реальном времени

Запуск: python testpy/monitor_sync.py [task_id]
"""

import requests
import time
import sys
from datetime import datetime

BACKEND_URL = "http://localhost:8000"
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwiZW1haWwiOiJhbmRyZXktbmNoQHlhbmRleC5ydSIsImV4cCI6MTc2NjgyOTUzNH0.8rzw2-OnMDQxZmUVgvmL2iefSAqaOnEIG5MBxNEKOB4"

def get_task_status(task_id: int):
    """Получает статус задачи синхронизации"""
    try:
        response = requests.get(
            f"{BACKEND_URL}/api/wb/sync-tasks/{task_id}",
            headers={"Authorization": f"Bearer {TOKEN}"},
            timeout=5
        )
        if response.status_code == 200:
            return response.json()
        else:
            print(f"❌ Ошибка API: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"❌ Ошибка запроса: {e}")
        return None

def format_time():
    """Форматирует текущее время"""
    return datetime.now().strftime("%H:%M:%S")

def main():
    """Главная функция"""
    if len(sys.argv) > 1:
        task_id = int(sys.argv[1])
    else:
        task_id = 27  # ID задачи по умолчанию

    print(f"\n📊 Мониторинг синхронизации (ID задачи: {task_id})")
    print(f"🕐 Время: {format_time()}")
    print("="*70)

    try:
        while True:
            task = get_task_status(task_id)

            if task:
                status_icon = {
                    'pending': '⏳',
                    'running': '🔄',
                    'completed': '✅',
                    'failed': '❌'
                }.get(task.get('status'), '❓')

                status = task.get('status', 'unknown')
                progress = task.get('progress', 0)
                message = task.get('message', '')
                records_imported = task.get('records_imported', 0)
                total_records = task.get('total_records', 0)
                error_message = task.get('error_message', '')

                # Очистка экрана и вывод статуса
                print(f"\033[2J\033[H", end="")
                print(f"📊 Мониторинг синхронизации (ID задачи: {task_id})")
                print(f"🕐 {format_time()}")
                print("="*70)
                print(f"Статус: {status_icon} {status.upper()}")
                print(f"Прогресс: {progress}%")
                print(f"Сообщение: {message}")
                print("-"*70)
                print(f"Загружено записей: {records_imported:,}")
                print(f"Всего (предв.): {total_records:,}")
                print("="*70)

                if status == 'completed':
                    print(f"\n✅ Синхронизация завершена!")
                    break

                if status == 'failed':
                    print(f"\n❌ Синхронизация не удалась!")
                    print(f"Ошибка: {error_message}")
                    break

            # Ожидание перед следующим запросом
            time.sleep(3)

    except KeyboardInterrupt:
        print(f"\n\n⏹️  Мониторинг остановлен")
    except Exception as e:
        print(f"\n\n❌ Ошибка: {e}")

if __name__ == "__main__":
    main()
