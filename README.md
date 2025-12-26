# И где бабло?

Приложение для продавцов на маркетплейсах, которое показывает текущие результаты торговли, unit экономику по категориям или позициям, и уведомляет в Telegram при критичных пороговых значениях.

## 🚀 Быстрый старт

**Новичок? Начните с [docs/SETUP.md](docs/SETUP.md) - там подробная инструкция по запуску и проверке всех сервисов.**

### Минимальный запуск (Docker)

```bash
# 1. Запуск бэкенда и БД
docker-compose up -d

# 2. Проверка бэкенда
curl http://localhost:8000/health

# 3. Проверка здоровья всех сервисов
python testpy/health_check.py

# 4. Запуск фронтенда
npm install
npm run dev
```

### Быстрый запуск (Локальная разработка)

```bash
# Автоматический запуск всех сервисов
./start_all.sh

# Остановка всех сервисов
./stop_all.sh

# Проверка здоровья сервисов
python testpy/health_check.py
```

- **Backend API:** http://localhost:8000
- **API Документация:** http://localhost:8000/docs
- **Frontend:** http://localhost:9002

 ## Технологический стек

 - **Frontend:** Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui
 - **Backend:** Python FastAPI, SQLAlchemy, Alembic
 - **Database:** PostgreSQL 15
 - **Queue:** Redis + Celery (для асинхронных задач синхронизации данных)
 - **Deployment:** Docker Compose

 **Важно:** Для работы синхронизации данных с Wildberries требуется запущенный Redis и Celery worker. См. [docs/SETUP.md](docs/SETUP.md) для подробностей.

## Структура проекта

```
 igdebablo/
 ├── backend/              # Python FastAPI бэкенд
 │   ├── app/
 │   │   ├── api/         # API роуты
 │   │   ├── models/      # SQLAlchemy модели
 │   │   ├── schemas/     # Pydantic схемы
 │   │   ├── services/    # Бизнес-логика
 │   │   ├── tasks/       # Celery задачи (синхронизация данных)
 │   │   └── telegram/    # Telegram бот
 │   ├── alembic/         # Миграции БД
 │   └── run.py           # Точка входа
 │
 ├── src/                 # Next.js фронтенд
 │   ├── app/             # Страницы и роуты
 │   ├── components/      # React компоненты
 │   └── lib/             # Утилиты и API клиент
 │
 ├── docs/                # Документация
 └── docker-compose.yml    # Docker конфигурация
```

## Основные функции

- 📊 **Дашборд** с ключевыми показателями (KPI)
- 💰 **Unit Economics** анализ по категориям и позициям
- 🔔 **Уведомления** в Telegram при критичных значениях
- 🔌 **Интеграция с Wildberries API** для синхронизации данных
- 💳 **Система подписок** (Free/Basic/Pro)
- ⚙️ **Настройки** и управление аккаунтами
- 📈 **Аналитика** продаж и прибыльности

## Документация

### Для начала работы
- **[docs/SETUP.md](docs/SETUP.md)** - Подробная инструкция по запуску и проверке сервисов
- **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)** - Руководство для разработчиков

### Техническая документация
- **[docs/api.md](docs/api.md)** - API документация (все endpoints)
- **[docs/STATUS.md](docs/STATUS.md)** - Статус реализации проекта
- **[docs/DOCKER.md](docs/DOCKER.md)** - Развертывание с Docker
- **[docs/DOCKER_QUICK_START.md](docs/DOCKER_QUICK_START.md)** - Быстрый старт с Docker

### Дополнительно
- **[docs/WB_CLASSIFICATION.md](docs/WB_CLASSIFICATION.md)** - Классификация операций Wildberries
- **[docs/TELEGRAM_BOT_SETUP.md](docs/TELEGRAM_BOT_SETUP.md)** - Настройка Telegram бота
- **[docs/ADMIN_SETUP.md](docs/ADMIN_SETUP.md)** - Настройка администратора
- **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)** - Решение проблем

## Быстрая проверка работоспособности

```bash
# Проверка всех сервисов
docker-compose ps
curl http://localhost:8000/health
curl http://localhost:9002
```

Подробнее в [docs/SETUP.md](docs/SETUP.md)

## Первые шаги после запуска

1. Откройте **API документацию:** http://localhost:8000/docs
2. Зарегистрируйте пользователя: `POST /api/auth/register`
3. Получите токен: `POST /api/auth/login`
4. Подключите аккаунт Wildberries: `POST /api/wb/accounts`
5. Откройте **фронтенд:** http://localhost:9002

 ## Разработка

 ### Backend

 ```bash
 cd backend
 source venv/bin/activate
 python run.py
 ```

 ### Celery Worker (для асинхронных задач)

 ```bash
 # Установка Redis (если не установлен)
 brew install redis  # macOS
 brew services start redis

 # Запуск Celery worker
 cd backend
 celery -A app.celery_app worker --loglevel=info
 ```

 **Примечание:** Celery worker требуется для синхронизации данных с Wildberries API.

### Frontend

```bash
npm run dev
```

### Миграции БД

```bash
# Создание миграции
cd backend
alembic revision --autogenerate -m "описание"

# Применение миграций
alembic upgrade head
```

 ## Переменные окружения

 ### Backend (.env)

  ```env
  DATABASE_URL=postgresql://deniszaplakhov@localhost:5432/igdebablo_db
 REDIS_URL=redis://localhost:6379/0
 JWT_SECRET=your-secret-key
 CORS_ORIGINS=http://localhost:9002
 TELEGRAM_BOT_TOKEN=your-bot-token
 ```

### Frontend (.env.local)

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Лицензия

Приватный проект
