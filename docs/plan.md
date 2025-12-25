# План разработки MVP И где бабло?

## Анализ текущего состояния

**Что уже есть:**
- Next.js 15 фронтенд с TypeScript
- UI компоненты (shadcn/ui)
- Страницы: Dashboard, Unit Economics, Settings, Admin
- Демо-данные в `src/lib/data.ts`
- Базовая структура приложения

**Что уже реализовано:**
- ✅ База данных PostgreSQL с моделями
- ✅ Система аутентификации (JWT, регистрация, вход)
- ✅ Интеграция с Wildberries API (клиент, синхронизация данных)
- ✅ API endpoints для работы с WB данными
- ✅ Расчет unit economics (profit, ROI, margin)
- ✅ API для дашборда и аналитики

**Что осталось для MVP:**
- Система уведомлений в Telegram
- Модель подписок
- Обновление фронтенда для работы с реальным API
- Развертывание на VPS

## Архитектура решения

### Гибридная архитектура: Next.js фронтенд + Python FastAPI бэкенд

```
Frontend (Next.js) → HTTP REST API → Backend (Python FastAPI) → PostgreSQL
                                              ↓
                                    Telegram Bot API
                                    Wildberries API
```

### Структура проекта

```
igdebablo/
├── frontend/                    # Next.js (текущий проект)
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   └── lib/
│   │       └── api.ts          # API клиент для бэкенда
│   └── package.json
│
├── backend/                     # Python FastAPI
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI приложение
│   │   ├── config.py           # Конфигурация
│   │   ├── database.py         # SQLAlchemy setup
│   │   │
│   │   ├── api/                # API роуты
│   │   │   ├── auth.py         # /api/auth/*
│   │   │   ├── users.py        # /api/users/*
│   │   │   ├── wb.py           # /api/wb/*
│   │   │   ├── subscriptions.py
│   │   │   └── notifications.py
│   │   │
│   │   ├── models/             # SQLAlchemy модели
│   │   │   ├── user.py
│   │   │   ├── subscription.py
│   │   │   ├── wb_account.py
│   │   │   └── sales_data.py
│   │   │
│   │   ├── schemas/            # Pydantic схемы
│   │   │   ├── user.py
│   │   │   └── ...
│   │   │
│   │   ├── services/           # Бизнес-логика
│   │   │   ├── auth_service.py
│   │   │   ├── wb_service.py   # Интеграция с WB API
│   │   │   ├── telegram_service.py
│   │   │   ├── alert_service.py
│   │   │   └── subscription_service.py
│   │   │
│   │   └── telegram/           # Telegram бот
│   │       ├── bot.py
│   │       └── handlers.py
│   │
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
│
├── docker-compose.yml           # Оркестрация всех сервисов
├── nginx.conf                   # Reverse proxy
└── README.md
```

## Технологический стек

- **Frontend:** Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui
- **Backend:** Python FastAPI (отдельный сервис)
- **Database:** PostgreSQL + SQLAlchemy ORM
- **Authentication:** JWT + bcrypt (Python)
- **External APIs:** Wildberries API, Telegram Bot API
- **Payments:** Stripe или YooKassa
- **Deployment:** VPS Ubuntu с Docker Compose или systemd, Nginx как reverse proxy
- **Monitoring:** (опционально) Sentry для ошибок

## Этапы реализации

### Этап 1: Настройка базы данных и ORM (Критично)

**Файлы для создания:**
- `backend/app/database.py` - настройка SQLAlchemy
- `backend/app/models/` - модели БД
- `backend/alembic.ini` - конфигурация миграций
- `backend/alembic/versions/` - миграции БД

**Таблицы БД:**
- `users` - пользователи (id, email, password_hash, telegram_id, api_token, created_at, updated_at)
- `subscriptions` - подписки (id, user_id, plan, status, expires_at, created_at, updated_at)
- `wb_accounts` - подключенные аккаунты WB (id, user_id, api_key, seller_id, is_active, created_at)
- `cost_prices` - себестоимость товаров (id, user_id, sku, cost_price, updated_at)
- `sales_data` - данные продаж WB (id, user_id, wb_account_id, nm_id, sku, sale_dt, price, quantity, commission, logistics, delivery_rub, cost_price, profit, roi, margin, category, brand, created_at)
- `notifications` - настройки уведомлений (id, user_id, telegram_chat_id, thresholds_json, is_active)
- `notification_log` - история уведомлений (id, user_id, type, message, sent_at)

**Структура таблицы sales_data (детально):**
- `id` - первичный ключ
- `user_id` - внешний ключ на users
- `wb_account_id` - внешний ключ на wb_accounts (у пользователя может быть несколько аккаунтов WB)
- `nm_id` - номенклатура WB (из API)
- `sku` - артикул продавца (из карточки товара или cost_prices)
- `sale_dt` - дата продажи
- `price` - цена продажи
- `quantity` - количество проданных единиц
- `commission` - комиссия маркетплейса
- `logistics` - стоимость логистики
- `delivery_rub` - стоимость доставки
- `cost_price` - себестоимость (из таблицы cost_prices)
- `profit` - прибыль (вычисляется: price - cost_price - commission - logistics)
- `roi` - ROI в процентах (вычисляется: (profit / cost_price) * 100)
- `margin` - маржа в процентах (вычисляется: (profit / price) * 100)
- `category` - категория товара
- `brand` - бренд товара
- `created_at` - время создания записи

**Зависимости:**
- `sqlalchemy` - ORM
- `alembic` - миграции БД
- `psycopg2-binary` - драйвер PostgreSQL

### Этап 2: Система аутентификации (Критично)

**Файлы для создания:**
- `backend/app/services/auth_service.py` - логика аутентификации
- `backend/app/api/auth.py` - эндпоинты аутентификации
- `backend/app/schemas/auth.py` - Pydantic схемы для auth
- `frontend/src/lib/api.ts` - API клиент
- Обновить `frontend/src/app/page.tsx` - подключить реальную аутентификацию
- Обновить `frontend/src/app/register/page.tsx` - подключить реальную регистрацию

**Зависимости:**
- `python-jose[cryptography]` - JWT токены
- `passlib[bcrypt]` - хеширование паролей

### Этап 3: Интеграция с Wildberries API (Критично)

**Получение API токена Wildberries:**

1. Войти в личный кабинет продавца: https://seller.wildberries.ru/
2. Перейти в раздел "Настройки" → "Интеграции по API"
3. Создать новый токен с необходимыми правами доступа:
   - Статистика и аналитика
   - Отчеты о продажах
   - Данные о заказах
   - Информация о товарах
4. Сохранить токен (отображается только один раз)

**Файлы для создания:**
- `backend/app/services/wb_service.py` - клиент для WB API
- `backend/app/services/wb_client.py` - низкоуровневый HTTP клиент
- `backend/app/schemas/wb.py` - Pydantic схемы для данных WB
- `backend/app/api/wb.py` - эндпоинты для WB
- `backend/app/services/sync_service.py` - синхронизация данных
- `backend/app/utils/wb_parser.py` - парсинг и нормализация данных WB

**Основные Wildberries API Endpoints для получения данных:**

1. **Отчеты о продажах и начислениях:**
   - `GET /api/v1/supplier/reportDetailByPeriod` - детальный отчет за период
   - `GET /api/v1/supplier/incomes` - поступления товаров
   - `GET /api/v1/supplier/orders` - заказы
   - `GET /api/v1/supplier/sales` - продажи
   - `GET /api/v1/supplier/stocks` - остатки товаров

2. **Аналитика и статистика:**
   - `GET /api/v1/supplier/analytics/nmReport/detail` - детальная аналитика по номенклатурам
   - `GET /api/v1/supplier/analytics/nmReport/grouped` - группированная аналитика

3. **Информация о товарах:**
   - `GET /api/v1/supplier/cards/list` - список карточек товаров
   - `GET /api/v1/supplier/cards/upload/list` - список загруженных карточек

4. **Финансовые данные:**
   - `GET /api/v1/supplier/payment` - платежи и начисления
   - `GET /api/v1/supplier/transactions` - транзакции

**Структура данных для расчета Unit Economics:**

Из WB API получаем:
- `nmId` (номенклатура) - аналог SKU
- `price` - цена продажи
- `commission` - комиссия маркетплейса
- `logistics` - логистика
- `delivery_rub` - стоимость доставки
- `sale_dt` - дата продажи
- `quantity` - количество
- `category` - категория товара

Расчетные поля (вычисляются на бэкенде):
- `cost_price` - себестоимость (из таблицы cost_prices)
- `profit` = price - cost_price - commission - logistics
- `roi` = (profit / cost_price) * 100
- `margin` = (profit / price) * 100

**Реализация клиента WB API:**

```python
# backend/app/services/wb_client.py
class WildberriesClient:
    BASE_URL = "https://api.wildberries.ru"
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.session = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={"Authorization": api_key},
            timeout=30.0
        )
    
    async def get_sales(self, date_from: str, date_to: str) -> List[Dict]:
        """Получить данные о продажах за период"""
        # GET /api/v1/supplier/sales
        pass
    
    async def get_orders(self, date_from: str, date_to: str) -> List[Dict]:
        """Получить заказы за период"""
        # GET /api/v1/supplier/orders
        pass
    
    async def get_payments(self, date_from: str, date_to: str) -> List[Dict]:
        """Получить начисления за период"""
        # GET /api/v1/supplier/payment
        pass
```

**Функционал:**
- Получение данных о продажах через WB API
- Получение данных о начислениях и комиссиях
- Получение данных о логистике
- Парсинг и нормализация данных
- Расчет unit economics (profit, ROI, margin)
- Сохранение в БД
- Периодическая синхронизация (cron job)
- Обработка ошибок и rate limiting
- Кэширование данных для снижения нагрузки на API

**Обработка ошибок:**
- Rate limiting (ограничения WB API: обычно 100 запросов/минуту)
- Retry механизм с экспоненциальной задержкой
- Валидация данных перед сохранением
- Логирование ошибок

**Использование данных из WB API:**

1. **Для Dashboard:**
   - Агрегация продаж за период (сумма по price * quantity)
   - Расчет выручки (продажи - возвраты)
   - Расчет расходов (commission + logistics + delivery_rub)
   - Расчет валовой прибыли (выручка - себестоимость - расходы)
   - Расчет возвратов (отдельный endpoint или фильтрация по статусу)
   - Временные ряды для графиков (группировка по дням/неделям/месяцам)

2. **Для Unit Economics:**
   - Группировка по SKU (nm_id или sku)
   - Группировка по категориям
   - Расчет средних показателей (средний ROI, средняя маржа)
   - Фильтрация по датам, категориям, брендам
   - Сортировка по прибыльности (profit, ROI)

3. **Для уведомлений:**
   - Проверка пороговых значений по SKU
   - Проверка пороговых значений по категориям
   - Выявление убыточных позиций (profit < 0)
   - Отслеживание изменений показателей

**Процесс синхронизации данных:**

1. Пользователь подключает аккаунт WB (вводит API токен)
2. Токен сохраняется в таблице `wb_accounts`
3. Первичная синхронизация:
   - Получение данных за последние 30 дней
   - Парсинг и нормализация
   - Сохранение в `sales_data`
4. Периодическая синхронизация (каждые 6 часов):
   - Получение новых данных с последней синхронизации
   - Обновление существующих записей
   - Расчет profit, ROI, margin
5. Обработка ошибок:
   - Если токен невалиден - уведомление пользователя
   - Если превышен rate limit - повтор через время
   - Логирование всех ошибок

**Зависимости:**
- `httpx` - асинхронный HTTP клиент для WB API (рекомендуется)
- `pydantic` - валидация данных
- `apscheduler` - планировщик задач для синхронизации
- `tenacity` - retry механизм с экспоненциальной задержкой
- `pandas` - обработка и агрегация данных (опционально, для сложных расчетов)

### Этап 4: Обновление существующих страниц (Критично)

**Dashboard (`frontend/src/app/(app)/dashboard/page.tsx`):**
- Подключить реальные данные из Python API
- Фильтрация по датам, магазинам, категориям
- Реальные расчеты KPI

**Unit Economics (`frontend/src/app/(app)/unit-economics/page.tsx`):**
- Заменить демо-данные на данные из Python API
- Добавить экспорт в CSV/Excel
- Добавить настройку пороговых значений для уведомлений

**Settings (`frontend/src/app/(app)/settings/page.tsx`):**
- Реальная интеграция с WB API (сохранение токена через Python API)
- Загрузка CSV с себестоимостью (отправка на Python API, парсинг и сохранение в БД)
- Настройки уведомлений (пороги, Telegram chat ID)

**Admin (`frontend/src/app/(app)/admin/page.tsx`):**
- Подключить данные из Python API
- Управление пользователями (блокировка, разблокировка)
- Просмотр подписок пользователей
- Статистика по пользователям

### Этап 5: Система уведомлений в Telegram (Важно)

**Файлы для создания:**
- `backend/app/telegram/bot.py` - Telegram бот клиент
- `backend/app/telegram/handlers.py` - обработчики команд бота
- `backend/app/services/telegram_service.py` - логика отправки уведомлений
- `backend/app/services/alert_service.py` - проверка пороговых значений
- `backend/app/api/notifications.py` - настройки уведомлений

**Типы уведомлений:**
- Торговля в убыток (profit < 0)
- Низкая маржа по SKU (ROI < порога)
- Низкая маржа по категории (средний ROI < порога)
- Критичные изменения показателей

**Зависимости:**
- `python-telegram-bot` или `aiogram` - Telegram Bot API

### Этап 6: Модель подписок (Важно)

**Файлы для создания:**
- `backend/app/services/subscription_service.py` - логика подписок
- `backend/app/schemas/subscription.py` - схемы подписок
- `backend/app/api/subscriptions.py` - управление подписками
- `frontend/src/app/(app)/subscription/page.tsx` - страница управления подпиской
- Middleware для проверки подписки на защищенных роутах

**Тарифные планы (пример):**
- Free: базовые функции, ограниченное количество SKU
- Basic: полный доступ к данным, уведомления
- Pro: расширенная аналитика, приоритетная поддержка

**Интеграция платежей:**
- `stripe` или `yookassa` для обработки платежей
- Webhook для обновления статуса подписки

### Этап 7: Фоновые задачи (Cron Jobs)

**Файлы для создания:**
- `backend/app/services/sync_service.py` - синхронизация данных WB
- `backend/app/services/alert_service.py` - проверка пороговых значений
- `backend/app/api/cron.py` - эндпоинт для cron (защищенный секретным ключом)

**Задачи:**
- Ежедневная синхронизация данных WB
- Проверка пороговых значений и отправка уведомлений
- Обновление статусов подписок

### Этап 8: Развертывание на VPS Ubuntu

**Файлы для создания:**
- `backend/Dockerfile` - контейнеризация Python приложения
- `frontend/Dockerfile` - контейнеризация Next.js приложения
- `docker-compose.yml` - оркестрация (frontend + backend + postgres + nginx)
- `backend/.env.example` - пример переменных окружения
- `frontend/.env.example` - пример переменных окружения
- `nginx.conf` - конфигурация Nginx (reverse proxy)
- `deploy/` - скрипты для развертывания

**Инфраструктура:**
- PostgreSQL на том же VPS или отдельном сервере
- Nginx как reverse proxy
- Docker Compose для оркестрации
- SSL сертификат (Let's Encrypt)

**Переменные окружения:**

Backend:
- `DATABASE_URL` - строка подключения к PostgreSQL
- `JWT_SECRET` - секрет для JWT
- `JWT_ALGORITHM` - алгоритм JWT (HS256)
- `WB_API_BASE_URL` - базовый URL WB API
- `TELEGRAM_BOT_TOKEN` - токен Telegram бота
- `TELEGRAM_WEBHOOK_SECRET` - секрет для webhook
- `STRIPE_SECRET_KEY` / `YOOKASSA_SECRET_KEY` - ключи платежной системы
- `CORS_ORIGINS` - разрешенные origins для CORS

Frontend:
- `NEXT_PUBLIC_API_URL` - URL Python API бэкенда

### Этап 9: Безопасность и оптимизация

**Улучшения:**
- Валидация данных (Pydantic схемы на бэкенде, Zod на фронтенде)
- Rate limiting для API
- CORS настройки
- Защита от SQL инъекций (SQLAlchemy)
- Хеширование паролей
- HTTPS обязателен
- Логирование ошибок

**Файлы:**
- `backend/app/middleware/rate_limit.py` - rate limiting
- `backend/app/middleware/cors.py` - CORS настройки
- `backend/app/utils/logger.py` - логирование

## Приоритеты для MVP

**Фаза 1 (Критично - основа MVP):**
1. База данных и ORM
2. Аутентификация
3. Интеграция с WB API (базовая)
4. Обновление страниц с реальными данными

**Фаза 2 (Важно - ключевой функционал):**
5. Система уведомлений в Telegram
6. Модель подписок (базовая)
7. Фоновые задачи

**Фаза 3 (Развертывание):**
8. Развертывание на VPS
9. Оптимизация и безопасность

## API Endpoints (Python FastAPI)

### Аутентификация
- `POST /api/auth/register` - регистрация
- `POST /api/auth/login` - вход
- `POST /api/auth/logout` - выход
- `GET /api/auth/me` - текущий пользователь

### Wildberries
- `POST /api/wb/accounts` - подключить аккаунт WB (сохранить API токен)
  - Body: `{ "api_key": "токен", "seller_id": "ID продавца" }`
- `GET /api/wb/accounts` - список подключенных аккаунтов WB
- `DELETE /api/wb/accounts/{id}` - отключить аккаунт WB
- `POST /api/wb/sync` - запустить синхронизацию данных вручную
  - Query params: `account_id` (опционально), `date_from`, `date_to`
- `GET /api/wb/sales` - данные о продажах (с фильтрами)
  - Query params: `date_from`, `date_to`, `category`, `sku`, `wb_account_id`
- `GET /api/wb/unit-economics` - unit economics данные (агрегированные)
  - Query params: `date_from`, `date_to`, `group_by` (sku/category), `category`, `sku`
  - Response: агрегированные данные с profit, ROI, margin
- `GET /api/wb/dashboard` - данные для дашборда (KPI)
  - Query params: `date_from`, `date_to`, `wb_account_id`
  - Response: продажи, выручка, расходы, прибыль, возвраты
- `GET /api/wb/stats` - статистика по периодам (для графиков)
  - Query params: `date_from`, `date_to`, `period` (day/week/month), `wb_account_id`

### Пользователи
- `GET /api/users` - список пользователей (admin)
- `GET /api/users/{id}` - информация о пользователе
- `PATCH /api/users/{id}/block` - заблокировать пользователя (admin)
- `PATCH /api/users/{id}/unblock` - разблокировать пользователя (admin)

### Подписки
- `GET /api/subscriptions/current` - текущая подписка
- `POST /api/subscriptions/upgrade` - обновить подписку
- `POST /api/subscriptions/webhook` - webhook от платежной системы

### Уведомления
- `GET /api/notifications/settings` - настройки уведомлений
- `PATCH /api/notifications/settings` - обновить настройки
- `POST /api/notifications/test` - тестовое уведомление

### Настройки
- `POST /api/settings/cost-prices` - загрузить CSV с себестоимостью
- `GET /api/settings/cost-prices` - получить себестоимость

## Следующие шаги

После подтверждения плана начнем с Фазы 1: создание структуры Python бэкенда и настройка базы данных.

