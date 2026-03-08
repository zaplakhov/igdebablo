# И где бабло?

Платформа аналитики для продавцов Wildberries: дашборд прибыли, unit-экономика, синхронизация данных WB, загрузка себестоимости и админ-панель.

## Что входит в проект

- `Frontend` — Next.js 15, React 19, TypeScript, Tailwind, shadcn/ui
- `Backend` — FastAPI, SQLAlchemy, Alembic
- `Async` — Redis, Celery Worker, Celery Beat
- `Data` — PostgreSQL

## Локальный запуск

Рекомендуемый способ для разработки:

```bash
# 1. Установить зависимости frontend
npm install

# 2. Запустить все локальные сервисы
make start

# 3. Проверить статус
make status
```

Доступные URL после запуска:

- Frontend: `http://localhost:9002`
- Backend API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Основные команды

```bash
make start            # запустить все локальные сервисы
make stop             # остановить сервисы без PostgreSQL/Redis
make stop-interactive # остановить сервисы с вопросами по PostgreSQL/Redis
make status           # показать статус сервисов
make health           # health-check всех сервисов

npm run dev           # frontend dev server на 9002
npm run build         # production build frontend
npm run lint          # ESLint
npm run typecheck     # TypeScript

./start_backend.sh    # только backend
./start_all.sh        # все локальные сервисы
./status.sh           # подробный статус
```

## Структура проекта

```text
igdebablo/
├── src/                        # Next.js App Router frontend
├── backend/                    # FastAPI backend
│   ├── app/                    # API, сервисы, модели, задачи
│   ├── alembic/                # миграции
│   └── tests/                  # unit/integration тесты
├── docs/                       # пользовательская и техническая документация
├── scripts/                    # вспомогательные shell-скрипты
├── start_all.sh                # запуск локального окружения
├── stop_all.sh                 # остановка локального окружения
├── status.sh                   # статус локального окружения
└── Makefile                    # короткие команды управления
```

## Ключевые возможности

- дашборд KPI по продажам и расходам
- unit-экономика по SKU и категориям
- синхронизация Wildberries через Celery
- загрузка CSV с себестоимостью
- Telegram-интеграция
- администрирование пользователей

## Документация

- `docs/README.md` — индекс документации
- `docs/QUICK_START.md` — быстрый старт
- `docs/SETUP.md` — полная настройка локального окружения
- `docs/DEVELOPMENT.md` — разработка и структура проекта
- `docs/SCRIPTS.md` — локальные скрипты и `Makefile`
- `docs/TROUBLESHOOTING.md` — типовые проблемы и решения
- `docs/DOCKER.md` — Docker/Coolify сценарии

## Docker

`docker-compose.yml` в текущей версии ориентирован на контейнерный стек backend/postgres/redis/celery/frontend и deployment-сценарии. Для локальной разработки основной и поддерживаемый путь — запуск через `make start` / `./start_all.sh`.

## Тестирование

```bash
python backend/tests/integration/health_check.py
python backend/tests/integration/run_all_tests.py

cd backend && python -m pytest tests/unit -v
```

## Примечание по окружению

- backend-скрипты сначала используют `backend/.venv`, затем `backend/venv`
- frontend работает на `9002`, backend на `8000`
- для синхронизации WB должны быть подняты backend, Redis и Celery Worker
