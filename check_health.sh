#!/bin/bash
#
# Скрипт для быстрой проверки здоровья всех сервисов перед разработкой
#

echo "🔍 ПРОВЕРКА ЗДОРОВЬЯ ПРИЛОЖЕНИЯ"
echo ""

# Проверка всех сервисов
python testpy/health_check.py

if [ $? -ne 0 ]; then
    echo ""
    echo "❌ Нельзя начинать разработку - сервисы не работают"
    echo ""
    echo "Для запуска сервисов:"
    echo "  1. Backend: ./start_backend.sh"
    echo "  2. Celery: cd backend && celery -A app.celery_app worker --loglevel=info"
    echo "  3. Frontend: npm run dev"
    echo ""
    exit 1
fi

echo ""
echo "✅ Все сервисы работают - можно начинать разработку!"
echo ""
