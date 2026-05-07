# Руководство по API И где бабло?

## Базовый URL

```
http://localhost:8000
```

## Аутентификация

Все защищенные endpoints требуют JWT токен в заголовке:
```
Authorization: Bearer <your_token>
```

### Регистрация

```http
POST /api/auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "password123"
}
```

**Ответ:**
```json
{
  "id": 1,
  "email": "user@example.com",
  "telegram_id": null,
  "is_active": true,
  "is_admin": false
}
```

### Вход

```http
POST /api/auth/login
Content-Type: application/x-www-form-urlencoded

username=user@example.com&password=password123
```

**Ответ:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### Получение информации о текущем пользователе

```http
GET /api/auth/me
Authorization: Bearer <token>
```

### Выход

```http
POST /api/auth/logout
Authorization: Bearer <token>
```

## Wildberries API

### Подключение аккаунта WB

```http
POST /api/wb/accounts
Authorization: Bearer <token>
Content-Type: application/json

{
  "api_key": "your-wb-api-token",
  "seller_id": "optional-seller-id"
}
```

### Получение списка аккаунтов

```http
GET /api/wb/accounts
Authorization: Bearer <token>
```

### Отключение аккаунта

```http
DELETE /api/wb/accounts/{account_id}
Authorization: Bearer <token>
```

### Инкрементальная синхронизация данных

```http
POST /api/wb/sync/incremental?wb_account_id=1&date_from=2024-01-01
Authorization: Bearer <token>
```

`wb_account_id` и `date_from` опциональны. Если `date_from` не задан, backend сам выберет дату от последней сохраненной строки или последние 7 дней. При подключении нового аккаунта через `POST /api/wb/accounts` полная синхронизация запускается автоматически.

**Ответ:**
```json
{
  "message": "Запущена инкрементная синхронизация для 1 аккаунтов",
  "tasks": [
    {
      "wb_account_id": 1,
      "task_id": 42
    }
  ],
  "date_from": "2024-01-01"
}
```

### Получение данных о продажах

```http
GET /api/wb/sales?date_from=2024-01-01&date_to=2024-01-31&category=Джинсы&sku=WJ-1025
Authorization: Bearer <token>
```

**Параметры:**
- `date_from` (опционально) - Дата начала (YYYY-MM-DD)
- `date_to` (опционально) - Дата окончания (YYYY-MM-DD)
- `category` (опционально) - Фильтр по категории
- `sku` (опционально) - Фильтр по SKU
- `account_id` (опционально) - Фильтр по аккаунту WB

### Получение Unit Economics данных

```http
GET /api/wb/unit-economics?group_by=sku&date_from=2024-01-01&date_to=2024-01-31
Authorization: Bearer <token>
```

**Параметры:**
- `group_by` - Группировка: `sku` или `category`
- `date_from` (опционально) - Дата начала
- `date_to` (опционально) - Дата окончания
- `category` (опционально) - Фильтр по категории
- `sku` (опционально) - Фильтр по SKU
- `account_id` (опционально) - Фильтр по аккаунту

**Ответ:**
```json
[
  {
    "sku": "WJ-1025",
    "category": null,
    "total_sales": 349900.0,
    "total_cost": 120000.0,
    "total_commission": 45500.0,
    "total_logistics": 25000.0,
    "total_profit": 159400.0,
    "avg_roi": 133.0,
    "avg_margin": 45.5,
    "quantity": 100
  }
]
```

### Получение данных для дашборда

```http
GET /api/wb/dashboard?date_from=2024-01-01&date_to=2024-01-31
Authorization: Bearer <token>
```

**Ответ:**
```json
{
  "sales": 4911236.0,
  "cost": 523069.0,
  "commission": 2452682.0,
  "logistics": 250000.0,
  "profit": 1529596.0,
  "gross_profit": 4388167.0,
  "date_from": "2024-01-01",
  "date_to": "2024-01-31"
}
```

## Примеры использования

### Python

```python
import httpx

BASE_URL = "http://localhost:8000"

# Регистрация
response = httpx.post(
    f"{BASE_URL}/api/auth/register",
    json={"email": "user@example.com", "password": "password123"}
)
user_data = response.json()

# Вход
response = httpx.post(
    f"{BASE_URL}/api/auth/login",
    data={"username": "user@example.com", "password": "password123"}
)
token = response.json()["access_token"]

# Подключение аккаунта WB
headers = {"Authorization": f"Bearer {token}"}
response = httpx.post(
    f"{BASE_URL}/api/wb/accounts",
    headers=headers,
    json={"api_key": "your-wb-token"}
)

# Инкрементальная синхронизация данных
response = httpx.post(
    f"{BASE_URL}/api/wb/sync/incremental",
    headers=headers,
    params={"date_from": "2024-01-01"}
)

# Получение данных
response = httpx.get(
    f"{BASE_URL}/api/wb/dashboard",
    headers=headers,
    params={"date_from": "2024-01-01", "date_to": "2024-01-31"}
)
dashboard_data = response.json()
```

### JavaScript/TypeScript

```typescript
const BASE_URL = 'http://localhost:8000';

// Регистрация
const registerResponse = await fetch(`${BASE_URL}/api/auth/register`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    email: 'user@example.com',
    password: 'password123'
  })
});
const userData = await registerResponse.json();

// Вход
const loginResponse = await fetch(`${BASE_URL}/api/auth/login`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: new URLSearchParams({
    username: 'user@example.com',
    password: 'password123'
  })
});
const { access_token } = await loginResponse.json();

// Использование токена
const headers = {
  'Authorization': `Bearer ${access_token}`,
  'Content-Type': 'application/json'
};

// Получение данных дашборда
const dashboardResponse = await fetch(
  `${BASE_URL}/api/wb/dashboard?date_from=2024-01-01&date_to=2024-01-31`,
  { headers }
);
const dashboardData = await dashboardResponse.json();
```

## Коды ошибок

- `200` - Успешный запрос
- `201` - Ресурс создан
- `204` - Успешное удаление
- `400` - Неверный запрос
- `401` - Не авторизован
- `403` - Доступ запрещен
- `404` - Ресурс не найден
- `500` - Внутренняя ошибка сервера

## Управление себестоимостью

### Создание/обновление себестоимости

```http
POST /api/cost-prices/
Authorization: Bearer <token>
Content-Type: application/json

{
  "sku": "WJ-1025",
  "cost_price": 1200.0
}
```

### Массовая загрузка себестоимости

```http
POST /api/cost-prices/bulk
Authorization: Bearer <token>
Content-Type: application/json

{
  "items": [
    {"sku": "WJ-1025", "cost_price": 1200.0},
    {"sku": "MT-4589", "cost_price": 400.0}
  ]
}
```

### Загрузка из CSV

```http
POST /api/cost-prices/upload-csv
Authorization: Bearer <token>
Content-Type: multipart/form-data

file: <CSV файл>
```

**Формат CSV:**
```csv
SKU,CostPrice
WJ-1025,1200
MT-4589,400
```

### Получение списка себестоимости

```http
GET /api/cost-prices/
Authorization: Bearer <token>
```

### Получение себестоимости по SKU

```http
GET /api/cost-prices/{sku}
Authorization: Bearer <token>
```

### Удаление себестоимости

```http
DELETE /api/cost-prices/{sku}
Authorization: Bearer <token>
```

## Управление пользователями (Admin)

### Получение списка пользователей

```http
GET /api/users/?skip=0&limit=100
Authorization: Bearer <admin_token>
```

### Получение информации о пользователе

```http
GET /api/users/{user_id}
Authorization: Bearer <admin_token>
```

### Блокировка пользователя

```http
PATCH /api/users/{user_id}/block
Authorization: Bearer <admin_token>
```

### Разблокировка пользователя

```http
PATCH /api/users/{user_id}/unblock
Authorization: Bearer <admin_token>
```

## Управление уведомлениями

### Получение настроек уведомлений

```http
GET /api/notifications/settings
Authorization: Bearer <token>
```

**Ответ:**
```json
{
  "id": 1,
  "telegram_chat_id": "123456789",
  "thresholds_json": {
    "min_roi": 50,
    "min_margin": 20,
    "alert_on_loss": true
  },
  "is_active": true
}
```

### Обновление настроек уведомлений

```http
PATCH /api/notifications/settings
Authorization: Bearer <token>
Content-Type: application/json

{
  "telegram_chat_id": "123456789",
  "thresholds": {
    "min_roi": 50,
    "min_margin": 20,
    "alert_on_loss": true
  },
  "is_active": true
}
```

### Отправка тестового уведомления

```http
POST /api/notifications/test
Authorization: Bearer <token>
```

### Ручная проверка алертов

```http
POST /api/notifications/check
Authorization: Bearer <token>
```

### Получение истории уведомлений

```http
GET /api/notifications/history?limit=50
Authorization: Bearer <token>
```

## Управление подписками

### Получение текущей подписки

```http
GET /api/subscriptions/current
Authorization: Bearer <token>
```

**Ответ:**
```json
{
  "id": 1,
  "plan": "free",
  "status": "active",
  "expires_at": null,
  "created_at": "2024-01-01T00:00:00"
}
```

### Обновление подписки

```http
POST /api/subscriptions/upgrade?plan=basic&duration_days=30
Authorization: Bearer <token>
```

**Параметры:**
- `plan` - План подписки: `free`, `basic`, `pro`
- `duration_days` - Длительность подписки в днях (по умолчанию 30)

### Проверка доступа

```http
GET /api/subscriptions/check-access?required_plan=basic
Authorization: Bearer <token>
```

**Ответ:**
```json
{
  "has_access": true,
  "required_plan": "basic",
  "current_subscription": "basic"
}
```

## Документация Swagger

Интерактивная документация доступна по адресу:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
