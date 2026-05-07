# API Документация И где бабло?

## Базовый URL

```
http://localhost:8000
```

## Аутентификация

Все защищенные endpoints требуют JWT токен в заголовке:
```
Authorization: Bearer <your_token>
```

---

## Endpoints

### Аутентификация

#### Регистрация пользователя

**POST** `/api/auth/register`

Создает нового пользователя в системе.

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "password123"
}
```

**Response:** `201 Created`
```json
{
  "id": 1,
  "email": "user@example.com",
  "telegram_id": null,
  "is_active": true,
  "is_admin": false
}
```

**Ошибки:**
- `400 Bad Request` - Пользователь с таким email уже существует

---

#### Вход пользователя

**POST** `/api/auth/login`

Аутентификация пользователя и получение JWT токена.

**Request Body (Form Data):**
```
username: user@example.com
password: password123
```

**Response:** `200 OK`
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**Ошибки:**
- `401 Unauthorized` - Неверный email или пароль

---

#### Получение информации о текущем пользователе

**GET** `/api/auth/me`

Возвращает информацию о текущем аутентифицированном пользователе.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`
```json
{
  "id": 1,
  "email": "user@example.com",
  "telegram_id": null,
  "is_active": true,
  "is_admin": false
}
```

**Ошибки:**
- `401 Unauthorized` - Токен недействителен или отсутствует
- `403 Forbidden` - Пользователь заблокирован

---

#### Выход пользователя

**POST** `/api/auth/logout`

Выход пользователя (на клиенте нужно удалить токен).

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`
```json
{
  "message": "Выход выполнен успешно"
}
```

---

## Примеры использования

### cURL

**Регистрация:**
```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password123"}'
```

**Вход:**
```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=user@example.com&password=password123"
```

**Получение информации о пользователе:**
```bash
curl -X GET http://localhost:8000/api/auth/me \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

### JavaScript (Fetch)

```javascript
// Регистрация
const register = async (email, password) => {
  const response = await fetch('http://localhost:8000/api/auth/register', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ email, password }),
  });
  return response.json();
};

// Вход
const login = async (email, password) => {
  const formData = new FormData();
  formData.append('username', email);
  formData.append('password', password);
  
  const response = await fetch('http://localhost:8000/api/auth/login', {
    method: 'POST',
    body: formData,
  });
  const data = await response.json();
  localStorage.setItem('token', data.access_token);
  return data;
};

// Получение информации о пользователе
const getMe = async () => {
  const token = localStorage.getItem('token');
  const response = await fetch('http://localhost:8000/api/auth/me', {
    headers: {
      'Authorization': `Bearer ${token}`,
    },
  });
  return response.json();
};
```

---

### Wildberries API

#### Подключение аккаунта Wildberries

**POST** `/api/wb/accounts`

Подключение аккаунта Wildberries с API токеном.

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "api_key": "ваш_api_токен_wb",
  "seller_id": "ID_продавца (опционально)"
}
```

**Response:** `201 Created`
```json
{
  "id": 1,
  "user_id": 1,
  "seller_id": "123456",
  "is_active": true,
  "created_at": "2024-01-15T10:00:00",
  "last_sync_at": null
}
```

**Ошибки:**
- `400 Bad Request` - Неверный API токен
- `401 Unauthorized` - Требуется аутентификация

---

#### Получение списка аккаунтов WB

**GET** `/api/wb/accounts`

Получение списка всех подключенных аккаунтов Wildberries.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`
```json
[
  {
    "id": 1,
    "user_id": 1,
    "seller_id": "123456",
    "is_active": true,
    "created_at": "2024-01-15T10:00:00",
    "last_sync_at": "2024-01-16T10:00:00"
  }
]
```

---

#### Отключение аккаунта WB

**DELETE** `/api/wb/accounts/{account_id}`

Отключение аккаунта Wildberries.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `204 No Content`

**Ошибки:**
- `404 Not Found` - Аккаунт не найден

---

#### Инкрементальная синхронизация данных из Wildberries

**POST** `/api/wb/sync/incremental`

Запуск фоновой инкрементальной синхронизации через Celery. Полная синхронизация истории запускается автоматически при подключении аккаунта через `POST /api/wb/accounts`.

**Headers:**
```
Authorization: Bearer <token>
```

**Query parameters:**
- `wb_account_id` — опциональный ID аккаунта WB. Если не указан, синхронизируются все аккаунты пользователя.
- `date_from` — опциональная дата начала. Если не указана, backend выбирает дату автоматически.

**Response:** `200 OK`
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

**Ошибки:**
- `404 Not Found` - Аккаунт WB не найден

---

#### Получение данных о продажах

**GET** `/api/wb/sales`

Получение данных о продажах с фильтрами.

**Headers:**
```
Authorization: Bearer <token>
```

**Query Parameters:**
- `date_from` (optional) - Дата начала (YYYY-MM-DD)
- `date_to` (optional) - Дата окончания (YYYY-MM-DD)
- `category` (optional) - Фильтр по категории
- `sku` (optional) - Фильтр по SKU
- `wb_account_id` (optional) - Фильтр по аккаунту WB

**Response:** `200 OK`
```json
[
  {
    "id": 1,
    "nm_id": "12345678",
    "sku": "ART-001",
    "sale_dt": "2024-01-15",
    "price": 2999.00,
    "quantity": 2,
    "commission": 390.00,
    "logistics": 250.00,
    "delivery_rub": 0.00,
    "cost_price": 1200.00,
    "profit": 1959.00,
    "roi": 163.25,
    "margin": 32.64,
    "category": "Джинсы",
    "brand": "Brand Name"
  }
]
```

---

#### Получение Unit Economics данных

**GET** `/api/wb/unit-economics`

Получение агрегированных данных unit economics.

**Headers:**
```
Authorization: Bearer <token>
```

**Query Parameters:**
- `date_from` (optional) - Дата начала (YYYY-MM-DD)
- `date_to` (optional) - Дата окончания (YYYY-MM-DD)
- `group_by` (required) - Группировка: "sku" или "category"
- `category` (optional) - Фильтр по категории
- `sku` (optional) - Фильтр по SKU

**Response:** `200 OK`
```json
[
  {
    "sku": "ART-001",
    "total_sales": 5998.00,
    "total_revenue": 5998.00,
    "total_cost": 2400.00,
    "total_profit": 1959.00,
    "avg_roi": 163.25,
    "avg_margin": 32.64,
    "items_count": 2
  }
]
```

---

#### Получение KPI для дашборда

**GET** `/api/wb/dashboard`

Получение ключевых показателей для дашборда.

**Headers:**
```
Authorization: Bearer <token>
```

**Query Parameters:**
- `date_from` (required) - Дата начала (YYYY-MM-DD)
- `date_to` (required) - Дата окончания (YYYY-MM-DD)
- `wb_account_id` (optional) - Фильтр по аккаунту WB

**Response:** `200 OK`
```json
{
  "sales": 450000.00,
  "revenue": 450000.00,
  "cost": 180000.00,
  "expenses": 112500.00,
  "gross_profit": 270000.00,
  "net_profit": 157500.00,
  "returns": 5000.00,
  "returns_percent": 1.11
}
```

---

### Управление себестоимостью

#### Создание/обновление себестоимости

**POST** `/api/cost-prices/`

Создание или обновление себестоимости товара.

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "sku": "ART-001",
  "cost_price": 1200.00
}
```

**Response:** `201 Created`

---

#### Массовая загрузка из CSV

**POST** `/api/cost-prices/upload-csv`

Загрузка себестоимости из CSV файла.

**Headers:**
```
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**Request Body (Form Data):**
```
file: <CSV файл>
```

**Формат CSV:**
```csv
SKU,CostPrice
ART-001,1200.00
ART-002,800.00
```

**Response:** `201 Created`

---

#### Получение списка себестоимости

**GET** `/api/cost-prices/`

Получение списка всей себестоимости пользователя.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`

---

### Управление пользователями (Admin)

#### Получение списка пользователей

**GET** `/api/users/`

Получение списка всех пользователей (только для админов).

**Headers:**
```
Authorization: Bearer <token>
```

**Query Parameters:**
- `skip` (optional) - Пропустить записей (по умолчанию 0)
- `limit` (optional) - Лимит записей (по умолчанию 100)

**Response:** `200 OK`

---

#### Блокировка пользователя

**PATCH** `/api/users/{user_id}/block`

Блокировка пользователя (только для админов).

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`

---

#### Разблокировка пользователя

**PATCH** `/api/users/{user_id}/unblock`

Разблокировка пользователя (только для админов).

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`

---

### Подписки

#### Получение текущей подписки

**GET** `/api/subscriptions/current`

Получение информации о текущей подписке пользователя.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`

---

#### Обновление подписки

**POST** `/api/subscriptions/upgrade`

Обновление подписки пользователя.

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
{
  "plan": "pro",
  "duration_days": 30
}
```

**Response:** `200 OK`

---

### Уведомления

#### Получение настроек уведомлений

**GET** `/api/notifications/settings`

Получение настроек уведомлений пользователя.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`

---

#### Обновление настроек уведомлений

**PATCH** `/api/notifications/settings`

Обновление настроек уведомлений.

**Headers:**
```
Authorization: Bearer <token>
```

**Request Body:**
```json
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

**Response:** `200 OK`

---

#### Отправка тестового уведомления

**POST** `/api/notifications/test`

Отправка тестового уведомления в Telegram.

**Headers:**
```
Authorization: Bearer <token>
```

**Response:** `200 OK`

---

#### История уведомлений

**GET** `/api/notifications/history`

Получение истории отправленных уведомлений.

**Headers:**
```
Authorization: Bearer <token>
```

**Query Parameters:**
- `limit` (optional) - Лимит записей (по умолчанию 50)

**Response:** `200 OK`

---

## Swagger UI

Интерактивная документация API доступна по адресу:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
