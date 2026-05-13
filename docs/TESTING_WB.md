# Тестирование с реальным токеном Wildberries

> Auth в текущей версии приложения работает через HttpOnly cookies. Для браузерной проверки достаточно выполнить `POST /api/auth/login` в Swagger/ReDoc или войти через frontend. Старые примеры с `Authorization: Bearer` остаются применимы только для ручных backend-запросов, если вы отдельно получили JWT; login endpoint больше не возвращает `access_token` в JSON.

## Получение API токена Wildberries

### Шаг 1: Вход в личный кабинет

1. Откройте https://seller.wildberries.ru/
2. Войдите в свой аккаунт продавца

### Шаг 2: Создание API токена

1. Перейдите в раздел **"Настройки"** → **"Интеграции по API"**
2. Нажмите **"Создать новый токен"**
3. Укажите название токена (например, "И где бабло? Integration")
4. Выберите необходимые права доступа:
   - ✅ Статистика и аналитика
   - ✅ Отчеты о продажах
   - ✅ Данные о заказах
   - ✅ Информация о товарах
5. Нажмите **"Создать"**
6. **ВАЖНО:** Скопируйте токен сразу, он отображается только один раз!

### Шаг 3: Сохранение токена

Сохраните токен в безопасном месте. Он понадобится для подключения аккаунта в приложении.

## Подключение аккаунта в приложении

### Вариант 1: Через Swagger UI (рекомендуется для тестирования)

1. Запустите приложение (локально или через Docker)

2. Откройте Swagger UI: http://localhost:8000/docs

3. Зарегистрируйтесь или войдите:
   - `POST /api/auth/register` - регистрация
   - `POST /api/auth/login` - вход
   - backend выставит HttpOnly cookie

4. Продолжайте выполнять защищенные endpoints в том же браузере/Swagger UI: cookie будет отправляться автоматически.

5. Подключите аккаунт WB:
   - Endpoint: `POST /api/wb/accounts`
   - Request body:
     ```json
     {
       "api_key": "ваш_wb_api_токен",
       "seller_id": "ID_продавца (опционально)"
     }
     ```
   - Нажмите **"Execute"**

6. Проверьте подключение:
   - Endpoint: `GET /api/wb/accounts`
   - Должен вернуться список подключенных аккаунтов

### Вариант 2: Через cURL

```bash
# 1. Регистрация
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "password123"}'

# 2. Вход и сохранение HttpOnly cookie
COOKIE_JAR=/tmp/igdebablo.cookies
curl -c "$COOKIE_JAR" -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test@example.com&password=password123"

# 3. Подключение аккаунта WB
curl -X POST http://localhost:8000/api/wb/accounts \
  -b "$COOKIE_JAR" \
  -H "Content-Type: application/json" \
  -d '{
    "api_key": "ваш_wb_api_токен",
    "seller_id": "ID_продавца"
  }'

# 4. Проверка подключенных аккаунтов
curl -X GET http://localhost:8000/api/wb/accounts \
  -b "$COOKIE_JAR"
```

### Вариант 3: Через Python скрипт

Создайте файл `test_wb_connection.py`:

```python
import requests

BASE_URL = "http://localhost:8000"
session = requests.Session()

# 1. Регистрация
register_response = session.post(
    f"{BASE_URL}/api/auth/register",
    json={"email": "test@example.com", "password": "password123"}
)
print("Регистрация:", register_response.json())

# 2. Вход: cookie сохраняется в session
login_response = session.post(
    f"{BASE_URL}/api/auth/login",
    data={"username": "test@example.com", "password": "password123"}
)
print("Вход:", login_response.json())

# 3. Подключение WB аккаунта
wb_response = session.post(
    f"{BASE_URL}/api/wb/accounts",
    json={
        "api_key": "ВАШ_WB_API_ТОКЕН",
        "seller_id": "ID_ПРОДАВЦА"
    }
)
print("Подключение WB:", wb_response.json())

# 4. Проверка аккаунтов
accounts_response = session.get(f"{BASE_URL}/api/wb/accounts")
print("Аккаунты:", accounts_response.json())
```

Запуск:
```bash
python test_wb_connection.py
```

## Синхронизация данных

После успешного подключения аккаунта можно синхронизировать данные:

### Через Swagger UI

1. Endpoint: `POST /api/wb/sync/incremental`
2. Query parameters: `wb_account_id` и `date_from` при необходимости
3. Нажмите **"Execute"**

### Через cURL

```bash
COOKIE_JAR=/tmp/igdebablo.cookies

curl -X POST "http://localhost:8000/api/wb/sync/incremental?wb_account_id=1&date_from=2024-01-01" \
  -b "$COOKIE_JAR" \
  -H "Content-Type: application/json"
```

## Загрузка себестоимости

Для корректного расчета unit economics нужно загрузить себестоимость товаров:

### Создание CSV файла

Создайте файл `cost_prices.csv`:

```csv
SKU,CostPrice
ART-001,1200.00
ART-002,800.00
ART-003,1500.00
```

### Загрузка через Swagger UI

1. Endpoint: `POST /api/cost-prices/upload-csv`
2. Выберите файл `cost_prices.csv`
3. Нажмите **"Execute"**

### Загрузка через cURL

```bash
curl -X POST http://localhost:8000/api/cost-prices/upload-csv \
  -b "$COOKIE_JAR" \
  -F "file=@cost_prices.csv"
```

## Получение данных

После синхронизации можно получить данные:

### Dashboard overview

```bash
curl -X POST http://localhost:8000/api/v1/dashboard/overview \
  -b "$COOKIE_JAR" \
  -H "Content-Type: application/json" \
  -d '{
    "period": {"from": "2024-01-01", "to": "2024-12-31"},
    "compare": "previous_period"
  }'
```

### Sync tasks

```bash
curl -X GET http://localhost:8000/api/wb/sync-tasks \
  -b "$COOKIE_JAR"
```

## Проверка работоспособности

### Тест 1: Проверка подключения

```bash
# Должен вернуть список аккаунтов
curl -X GET http://localhost:8000/api/wb/accounts \
  -b "$COOKIE_JAR"
```

### Тест 2: Проверка синхронизации

```bash
# Синхронизация за последние 7 дней
curl -X POST "http://localhost:8000/api/wb/sync/incremental" \
  -b "$COOKIE_JAR" \
  -H "Content-Type: application/json"
```

### Тест 3: Проверка данных

```bash
# Получение dashboard overview
curl -X POST http://localhost:8000/api/v1/dashboard/overview \
  -b "$COOKIE_JAR" \
  -H "Content-Type: application/json" \
  -d '{
    "period": {"from": "2024-12-16", "to": "2024-12-23"},
    "compare": "previous_period"
  }' | jq '.summary.cards | length'
```

## Возможные ошибки

### Ошибка: "Неверный API токен"

**Причина:** Токен неверный или истек срок действия.

**Решение:**
1. Проверьте правильность токена
2. Создайте новый токен в личном кабинете WB
3. Обновите токен в приложении

### Ошибка: "Rate limit exceeded"

**Причина:** Превышен лимит запросов к WB API (обычно 100 запросов/минуту).

**Решение:**
1. Подождите несколько минут
2. Уменьшите период синхронизации
3. Используйте пагинацию для больших объемов данных

### Ошибка: "Connection timeout"

**Причина:** Проблемы с сетью или WB API недоступен.

**Решение:**
1. Проверьте интернет-соединение
2. Проверьте статус WB API
3. Увеличьте timeout в настройках клиента

## Рекомендации

1. **Начните с небольшого периода** синхронизации (например, последние 7 дней)
2. **Загрузите себестоимость** перед синхронизацией для корректных расчетов
3. **Проверяйте логи** при возникновении проблем
4. **Используйте Swagger UI** для удобного тестирования
5. **Сохраняйте токены** в безопасном месте

## Следующие шаги

После успешного подключения и синхронизации:

1. Проверьте данные в дашборде: `POST /api/v1/dashboard/overview`
2. Проверьте sync tasks: `GET /api/wb/sync-tasks`
3. Настройте уведомления: `PATCH /api/notifications/settings`
4. Интегрируйте с фронтендом через `src/lib/api/*`
