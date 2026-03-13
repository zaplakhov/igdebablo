#!/bin/bash
#
# Скрипт для запуска backend из корня проекта
#

echo "🚀 Запуск backend..."
echo ""

cd backend

# Проверка виртуального окружения
if [ -d ".venv" ]; then
    VENV_DIR=".venv"
elif [ -d "venv" ]; then
    VENV_DIR="venv"
else
    echo "⚠️  Виртуальное окружение не найдено. Создание..."
    python3 -m venv .venv
    VENV_DIR=".venv"
    echo "✅ Виртуальное окружение создано"
fi

# Активация виртуального окружения
source "$VENV_DIR/bin/activate"

# Установка зависимостей (если нужно)
echo "📦 Проверка зависимостей..."
pip install -q -r requirements.txt

# Применение миграций
echo "🗄️  Применение миграций..."
alembic upgrade head

# Запуск backend
echo "🎯 Запуск FastAPI сервера..."
echo "Backend будет доступен на http://localhost:8000"
echo "Нажмите Ctrl+C для остановки"
echo ""

python run.py
