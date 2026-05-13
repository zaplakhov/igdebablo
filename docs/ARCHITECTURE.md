# Архитектура приложения "И где бабло?"

## Обзор системы

Приложение представляет собой систему аналитики продаж на маркетплейсах с интеграцией Wildberries API. Архитектура построена на принципах разделения ответственности и масштабируемости.

## Архитектурная диаграмма

```mermaid
graph TB
    subgraph "Frontend Layer"
        NextJS[Next.js 15 App]
        Components[React Components]
        Hooks[Custom Hooks]
        NextJS --> Components
        Components --> Hooks
    end
    
    subgraph "API Layer"
        FastAPI[FastAPI Backend]
        Auth[Auth Routes]
        WB[WB Routes]
        Users[Users Routes]
        FastAPI --> Auth
        FastAPI --> WB
        FastAPI --> Users
    end
    
    subgraph "Business Logic"
        Services[Services Layer]
        WBAccountsService[WB Accounts Service]
        WBSyncService[WB Sync Service]
        WBQueryService[WB Query Service]
        WBKPIsService[WB KPIs Service]
        AuthService[Auth Service]
        SyncService[Sync Service]
        Services --> WBAccountsService
        Services --> WBSyncService
        Services --> WBQueryService
        Services --> WBKPIsService
        Services --> AuthService
        Services --> SyncService
    end
    
    subgraph "Data Layer"
        PostgreSQL[(PostgreSQL)]
        Redis[(Redis Cache)]
        Models[SQLAlchemy Models]
        Services --> Models
        Models --> PostgreSQL
        Services --> Redis
    end
    
    subgraph "Background Tasks"
        Celery[Celery Worker]
        CeleryBeat[Celery Beat]
        Tasks[Sync Tasks]
        Celery --> Tasks
        CeleryBeat --> Tasks
        Tasks --> Services
    end
    
    subgraph "External APIs"
        WBAPI[Wildberries API]
        TelegramAPI[Telegram Bot API]
        Services --> WBAPI
        Services --> TelegramAPI
    end
    
    NextJS --> FastAPI
    FastAPI --> Services
```

## Компоненты системы

### Frontend (Next.js)

**Технологии:**
- Next.js 15 с App Router
- React 19
- TypeScript 5
- Tailwind CSS
- shadcn/ui компоненты

**Структура:**
- `src/app/` - Страницы и роуты
- `src/components/` - React компоненты
  - `dashboard/` - Компоненты дашборда (DashboardKPIs, DashboardFilters, DashboardCharts)
  - `ui/` - UI компоненты (shadcn/ui)
  - `common/` - Общие компоненты
- `src/hooks/` - Кастомные хуки (use-dashboard-data)
- `src/lib/` - Утилиты и API клиент
- `src/contexts/` - React контексты (LanguageContext)

**Оптимизации:**
- Мемоизация вычислений через `useMemo()`
- Кастомные хуки для кэширования данных
- Разбиение больших компонентов на меньшие

### Backend (FastAPI)

**Технологии:**
- FastAPI
- SQLAlchemy ORM
- Alembic для миграций
- Pydantic для валидации
- Celery для фоновых задач
- Redis для кэширования и очередей

**Структура:**
- `app/api/` - API роуты (auth, wb, users, cost_prices, etc.)
- `app/services/` - Бизнес-логика
- `app/models/` - SQLAlchemy модели
- `app/schemas/` - Pydantic схемы
- `app/tasks/` - Celery задачи
- `app/utils/` - Утилиты (cache, wb_parser, encryption)

**Оптимизации:**
- Redis кэширование для KPI запросов
- Bulk операции для массовых вставок
- Составные индексы БД
- Rate limiting для защиты API
- Структурированное логирование

### База данных (PostgreSQL)

**Модели:**
- `users` - Пользователи
- `wb_accounts` - Аккаунты Wildberries
- `sales_data` - Данные о продажах
- `cost_prices` - Себестоимость товаров
- `wb_advert_stats` - Статистика рекламы
- `subscriptions` - Подписки пользователей
- `notifications` - Настройки уведомлений

**Индексы:**
- Составные индексы: `(user_id, sale_dt)`, `(wb_account_id, sale_dt)`, `(user_id, category, sale_dt)`
- Уникальный индекс: `(wb_account_id, srid)` для предотвращения дубликатов
- Индексы на часто используемых полях: `operation_type`, `category`, `sale_dt`

### Кэширование (Redis)

**Использование:**
- Кэширование KPI запросов (TTL 10 минут)
- Очереди задач Celery
- Rate limiting (slowapi)

**Стратегия кэширования:**
- Ключи кэша: `kpi:user_id:{id}:date_from:{date}:date_to:{date}:...`
- Инвалидация при синхронизации данных
- Автоматическое истечение через TTL

### Фоновые задачи (Celery)

**Задачи:**
- `sync_wb_full_history` - Полная синхронизация истории продаж
- `sync_wb_incremental` - Инкрементное обновление (ежедневно)
- `sync_wb_check_corrections` - Проверка корректировок (каждые 6 часов)
- `sync_advertising_expenses` - Синхронизация рекламных расходов

**Расписание:**
- Инкрементная синхронизация: ежедневно в 00:00 MSK
- Проверка корректировок: каждые 6 часов

## Потоки данных

### Синхронизация данных Wildberries

```mermaid
sequenceDiagram
    participant User
    participant API
    participant Celery
    participant WBAPI as WB API
    participant DB as PostgreSQL
    participant Redis
    
    User->>API: Запрос синхронизации
    API->>Celery: Запуск задачи
    Celery->>WBAPI: Запрос данных
    WBAPI-->>Celery: Данные о продажах
    Celery->>Celery: Нормализация и классификация
    Celery->>DB: Bulk вставка данных
    Celery->>Redis: Инвалидация кэша KPI
    Celery-->>API: Статус синхронизации
    API-->>User: Результат
```

### Запрос KPI для дашборда

```mermaid
sequenceDiagram
    participant Frontend
    participant API
    participant Cache as Redis Cache
    participant DB as PostgreSQL
    
    Frontend->>API: POST /api/v1/dashboard/overview
    API->>Cache: Проверка кэша
    alt Кэш найден
        Cache-->>API: Данные из кэша
    else Кэш отсутствует
        API->>DB: Запрос KPI
        DB-->>API: Данные
        API->>Cache: Сохранение в кэш (TTL 10 мин)
    end
    API-->>Frontend: KPI данные
```

## Безопасность

- **Аутентификация:** JWT токены с истечением через 24 часа
- **Авторизация:** Проверка прав доступа на уровне endpoints
- **Rate Limiting:** Ограничение запросов (10/мин для login, 5/мин для register)
- **Валидация:** Pydantic схемы для валидации входных данных
- **Шифрование:** API токены Wildberries шифруются перед сохранением

## Производительность

### Оптимизации БД
- Составные индексы для частых запросов
- Bulk операции для массовых вставок (batch size 500-1000)
- Дедупликация через уникальный индекс на `(wb_account_id, srid)`

### Оптимизации API
- Redis кэширование KPI запросов (TTL 10 минут)
- Инвалидация кэша при синхронизации
- Структурированное логирование для быстрого анализа

### Оптимизации Frontend
- Мемоизация вычислений через `useMemo()`
- Разбиение больших компонентов
- Кастомные хуки для управления состоянием

## Мониторинг

- **Логирование:** Структурированное логирование через structlog
- **Ошибки:** Sentry для отслеживания ошибок (опционально)
- **Health Checks:** Расширенные health check endpoints
- **Метрики:** Время ответа API, количество запросов

## Развертывание

### Docker
- Multi-stage build для уменьшения размера образов
- Health checks для всех сервисов
- Оптимизированные Dockerfile с минимальными зависимостями

### Сервисы
- PostgreSQL 15
- Redis 7
- FastAPI Backend
- Celery Worker
- Celery Beat

## Масштабирование

- Горизонтальное масштабирование: несколько Celery workers
- Вертикальное масштабирование: увеличение пула соединений БД
- Кэширование: Redis для снижения нагрузки на БД
- Асинхронность: Celery для фоновых задач
