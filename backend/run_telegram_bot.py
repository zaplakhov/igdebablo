#!/usr/bin/env python3
"""
Скрипт для запуска Telegram бота
"""
import asyncio
import sys
import os
from pathlib import Path

# Добавляем путь к приложению
backend_dir = Path(__file__).parent.absolute()
sys.path.insert(0, str(backend_dir))

# Устанавливаем рабочую директорию для правильной загрузки .env
os.chdir(backend_dir)

# Проверяем наличие .env файла
env_file = backend_dir / ".env"
if not env_file.exists():
    # Пробуем найти .env в корне проекта
    root_env = backend_dir.parent / ".env"
    if root_env.exists():
        # Копируем переменные из корневого .env
        import subprocess
        result = subprocess.run(
            ["grep", "TELEGRAM_BOT_TOKEN", str(root_env)],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            # Если токен найден в корневом .env, используем его
            pass

from app.telegram.bot_handler import run_bot


if __name__ == "__main__":
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        print("\nБот остановлен пользователем")
    except Exception as e:
        print(f"Ошибка при запуске бота: {e}")
        sys.exit(1)
