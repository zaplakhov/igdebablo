#!/bin/bash
# Скрипт для проверки состояния бэкенда

echo "🔍 Проверка состояния бэкенда..."
echo ""

# Проверка порта
echo "1. Проверка порта 8000:"
if lsof -i :8000 > /dev/null 2>&1; then
    echo "   ✅ Порт 8000 занят"
    lsof -i :8000 | head -3
else
    echo "   ❌ Порт 8000 свободен - бэкенд не запущен"
fi

echo ""

# Проверка health endpoint
echo "2. Проверка /health endpoint:"
HEALTH_RESPONSE=$(curl -s http://localhost:8000/health 2>&1)
if [ $? -eq 0 ]; then
    echo "   ✅ Бэкенд отвечает: $HEALTH_RESPONSE"
else
    echo "   ❌ Бэкенд не отвечает: $HEALTH_RESPONSE"
fi

echo ""

# Проверка CORS
echo "3. Проверка CORS для localhost:3000:"
CORS_RESPONSE=$(curl -s -X OPTIONS \
    -H "Origin: http://localhost:3000" \
    -H "Access-Control-Request-Method: DELETE" \
    -H "Access-Control-Request-Headers: authorization" \
    -v http://localhost:8000/api/wb/accounts/1 2>&1 | grep -i "access-control-allow-origin")
if [ -n "$CORS_RESPONSE" ]; then
    echo "   ✅ CORS настроен правильно"
    echo "   $CORS_RESPONSE"
else
    echo "   ❌ Проблема с CORS"
fi

echo ""
echo "📝 Для запуска бэкенда выполните:"
echo "   cd backend && python run.py"
echo ""
echo "   или"
echo ""
echo "   docker-compose up backend"


