#!/bin/bash
# Скрипт для тестирования подключения к Wildberries API через приложение

set -e

API_URL="${API_URL:-http://localhost:8000}"
WB_TOKEN="${WB_TOKEN:-}"

echo "🧪 Тестирование подключения к Wildberries API"
echo "=============================================="
echo ""

# Проверка наличия токена
if [ -z "$WB_TOKEN" ]; then
    echo "❌ Ошибка: WB_TOKEN не установлен"
    echo ""
    echo "Использование:"
    echo "  export WB_TOKEN='ваш_wb_api_токен'"
    echo "  ./scripts/test_wb_api.sh"
    echo ""
    exit 1
fi

# Шаг 1: Регистрация
echo "📝 Шаг 1: Регистрация пользователя..."
REGISTER_RESPONSE=$(curl -s -X POST "$API_URL/api/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@igdebablo.local",
    "password": "test123456"
  }')

if echo "$REGISTER_RESPONSE" | grep -q "email"; then
    echo "✅ Пользователь зарегистрирован"
else
    echo "⚠️  Пользователь уже существует или ошибка регистрации"
fi

echo ""

# Шаг 2: Вход
echo "🔐 Шаг 2: Вход в систему..."
LOGIN_RESPONSE=$(curl -s -X POST "$API_URL/api/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test@igdebablo.local&password=test123456")

TOKEN=$(echo "$LOGIN_RESPONSE" | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)

if [ -z "$TOKEN" ]; then
    echo "❌ Ошибка: Не удалось получить токен"
    echo "Ответ: $LOGIN_RESPONSE"
    exit 1
fi

echo "✅ Токен получен: ${TOKEN:0:20}..."
echo ""

# Шаг 3: Подключение WB аккаунта
echo "🔌 Шаг 3: Подключение аккаунта Wildberries..."
WB_RESPONSE=$(curl -s -X POST "$API_URL/api/wb/accounts" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{
    \"api_key\": \"$WB_TOKEN\"
  }")

if echo "$WB_RESPONSE" | grep -q "id"; then
    ACCOUNT_ID=$(echo "$WB_RESPONSE" | grep -o '"id":[0-9]*' | cut -d':' -f2)
    echo "✅ Аккаунт WB подключен (ID: $ACCOUNT_ID)"
else
    echo "❌ Ошибка подключения аккаунта"
    echo "Ответ: $WB_RESPONSE"
    exit 1
fi

echo ""

# Шаг 4: Синхронизация данных
echo "📥 Шаг 4: Синхронизация данных (последние 7 дней)..."
DATE_TO=$(date -u +%Y-%m-%d)
DATE_FROM=$(date -u -d "7 days ago" +%Y-%m-%d 2>/dev/null || date -u -v-7d +%Y-%m-%d 2>/dev/null || date -u +%Y-%m-%d)

SYNC_RESPONSE=$(curl -s -X POST "$API_URL/api/wb/sync" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{
    \"date_from\": \"$DATE_FROM\",
    \"date_to\": \"$DATE_TO\",
    \"account_id\": $ACCOUNT_ID
  }")

if echo "$SYNC_RESPONSE" | grep -q "count"; then
    COUNT=$(echo "$SYNC_RESPONSE" | grep -o '"count":[0-9]*' | cut -d':' -f2)
    echo "✅ Синхронизация завершена. Записей: $COUNT"
else
    echo "⚠️  Синхронизация завершена с предупреждениями"
    echo "Ответ: $SYNC_RESPONSE"
fi

echo ""

# Шаг 5: Получение данных
echo "📊 Шаг 5: Получение данных о продажах..."
SALES_RESPONSE=$(curl -s -X GET "$API_URL/api/wb/sales?date_from=$DATE_FROM&date_to=$DATE_TO" \
  -H "Authorization: Bearer $TOKEN")

SALES_COUNT=$(echo "$SALES_RESPONSE" | grep -o '{"id":' | wc -l)
echo "✅ Получено записей о продажах: $SALES_COUNT"

echo ""
echo "🎉 Все тесты пройдены успешно!"
echo ""
echo "📋 Следующие шаги:"
echo "   1. Откройте http://localhost:8000/docs для работы с API"
echo "   2. Проверьте данные через GET /api/wb/sales"
echo "   3. Изучите unit economics через GET /api/wb/unit-economics"

