# И где бабло?

Аналитическая платформа для продавцов Wildberries. Показывает реальную прибыль, unit-экономику и уведомляет в Telegram о важных событиях.

## 🏗️ Архитектура

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              КЛИЕНТ                                      │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                     Next.js 15 Frontend                          │    │
│  │   React 19 + TypeScript + Tailwind CSS + shadcn/ui               │    │
│  └─────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                               BACKEND                                    │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────┐  │
│  │   FastAPI       │  │  MetricsService │  │    WB API Client        │  │
│  │   REST API      │──│  KPI расчёты    │──│    + RateLimitManager   │  │
│  │   /api/v1/*     │  │  Unit-экономика │  │    Exponential backoff  │  │
│  └────────┬────────┘  └─────────────────┘  └────────────┬────────────┘  │
│           │                                              │               │
│  ┌────────┴────────┐  ┌─────────────────┐  ┌────────────┴────────────┐  │
│  │   Auth Service  │  │  TokenValidator │  │    Celery Workers       │  │
│  │   JWT + bcrypt  │  │  Проверка прав  │  │    Фоновая синхронизация│  │
│  └─────────────────┘  └─────────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                    │                                   │
         ┌──────────┴──────────┐             ┌──────────┴──────────┐
         ▼                     ▼             ▼                     ▼
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────────────────┐
│   PostgreSQL    │   │     Redis       │   │      Wildberries API        │
│   База данных   │   │   Cache + Queue │   │   Данные о продажах         │
│   + SyncLog     │   │   L1/L2 кэш     │   │   Отчёты, статистика        │
└─────────────────┘   └─────────────────┘   └─────────────────────────────┘
```

## 🚀 Быстрый старт

```bash
# 1. Клонирование и настройка
git clone <repo>
cp .env.example .env

# 2. Запуск всех сервисов
./start_all.sh

# 3. Проверка статуса
./status.sh
```

**URL:**
- 🌐 Frontend: http://localhost:9002
- 🔌 API: http://localhost:8000
- 📚 Swagger: http://localhost:8000/docs
- 📖 ReDoc: http://localhost:8000/redoc

## 📊 Возможности

| Функция | Описание |
|---------|----------|
| 📈 **Дашборд** | KPI: выручка, прибыль, расходы, возвраты |
| 💰 **Unit-экономика** | Анализ прибыльности по SKU |
| 🔄 **Синхронизация** | Автоматическое обновление данных из WB |
| 🔔 **Уведомления** | Telegram бот для оповещений |
| 📦 **Себестоимость** | Загрузка и управление ценами закупки |

## 🛠️ Технологии

### Frontend
- **Next.js 16** с App Router
- **React 19** + TypeScript 5.9
- **Tailwind CSS** + shadcn/ui
- **Chart.js** для графиков

### Backend
- **FastAPI 0.135** + Pydantic v2
- **SQLAlchemy 2.0** + Alembic
- **Celery** + Redis (очереди)
- **PostgreSQL 15**
- **Python 3.12**

### Minimum Runtime Requirements
- **Node.js**: 20.9+ (LTS)
- **Python**: 3.12
- **PostgreSQL**: 15.x
- **Redis**: 7.x

### Сервисы
- **MetricsService** — расчёт KPI по формулам
- **RateLimitManager** — защита от rate-limit WB API
- **TokenValidator** — валидация WB токенов

## 📁 Структура проекта

```
igdebablo/
├── backend/
│   ├── app/
│   │   ├── api/           # REST endpoints
│   │   ├── models/        # SQLAlchemy модели
│   │   ├── services/      # Бизнес-логика
│   │   │   ├── metrics_service.py    # KPI расчёты
│   │   │   ├── wb_service.py         # WB интеграция
│   │   │   └── wb_client.py          # HTTP клиент
│   │   ├── utils/
│   │   │   ├── cache.py              # L1/L2 кэширование
│   │   │   ├── rate_limit_manager.py # Rate limiting
│   │   │   └── token_validator.py    # Валидация токенов
│   │   └── tasks/         # Celery задачи
│   └── tests/             # Юнит-тесты (53+)
├── src/                   # Next.js frontend
├── scripts/
│   ├── debug/             # Отладочные скрипты
│   └── sync/              # Скрипты синхронизации
├── docs/                  # Документация
└── docker-compose.yml
```

## 📚 Документация

| Документ | Описание |
|----------|----------|
| [docs/SETUP.md](docs/SETUP.md) | Полная инструкция по установке |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Руководство разработчика |
| [docs/api.md](docs/api.md) | API документация |
| [docs/DOCKER.md](docs/DOCKER.md) | Docker развёртывание |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Архитектура системы |
| [docs/WB_CLASSIFICATION.md](docs/WB_CLASSIFICATION.md) | Классификация операций WB |

## 🧪 Тестирование

```bash
cd backend

# Все тесты
python -m pytest tests/ -v

# Только unit-тесты (без БД)
python -m pytest tests/test_metrics_service.py tests/test_token_validator.py tests/test_cache.py -v
```

**Покрытие:** 53+ тестов

## ⚙️ Переменные окружения

### Backend (.env)
```env
DATABASE_URL=postgresql://user@localhost:5432/igdebablo_db
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=your-secret-key
CORS_ORIGINS=http://localhost:9002
TELEGRAM_BOT_TOKEN=your-bot-token
```

### Frontend (.env.local)
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## 📝 Команды разработки

### Frontend
```bash
npm run dev           # Запуск Next.js dev сервера (порт 9002)
npm run build         # Production сборка
npm run start         # Запуск production сервера
npm run lint          # Проверка кода ESLint (non-interactive)
npm run typecheck     # Проверка типов TypeScript
```

**Примечание:** Линтер работает в non-interactive режиме и не требует пользовательского ввода.

### Backend
```bash
cd backend && source venv/bin/activate && python run.py

# Celery worker
celery -A app.celery_app worker --loglevel=info

# Миграции
alembic revision --autogenerate -m "описание"
alembic upgrade head

# Статус системы
curl http://localhost:8000/status
```

## 📄 Лицензия

Приватный проект © 2024
