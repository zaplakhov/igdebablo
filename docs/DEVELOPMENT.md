# Разработка

## Структура проекта

```text
igdebablo/
├── src/                        # Next.js App Router frontend
│   ├── app/                    # страницы и layout'ы
│   ├── components/             # UI и общие компоненты
│   ├── contexts/               # LanguageContext и др.
│   ├── hooks/                  # клиентские hooks
│   └── lib/                    # API-клиент и утилиты
├── backend/
│   ├── app/                    # API, сервисы, модели, celery tasks
│   ├── alembic/                # миграции
│   ├── scripts/                # служебные backend-скрипты
│   └── tests/                  # unit и integration тесты
├── docs/
├── scripts/
└── Makefile / start_all.sh / status.sh
```

## Быстрый рабочий цикл

```bash
npm install
make start
make status
```

После изменений:

```bash
npm run typecheck
npm run lint
npm run test:api-boundaries
cd backend && python -m pytest tests/unit -v
```

## Frontend

Текущий стек:

- Next.js 15
- React 19
- TypeScript 5
- Tailwind CSS
- shadcn/ui
- Recharts

Основные команды:

```bash
npm run dev
npm run build
npm run lint
npm run typecheck
```

Frontend доступен на `http://localhost:9002`.

## Backend

Текущий стек:

- FastAPI
- SQLAlchemy
- Alembic
- PostgreSQL
- Redis
- Celery Worker / Beat

Ручной запуск:

```bash
cd backend

if [ -d .venv ]; then
  source .venv/bin/activate
else
  source venv/bin/activate
fi

alembic upgrade head
python run.py
```

Backend доступен на `http://localhost:8000`.

## Качество кода

### Frontend

```bash
npm run typecheck
npm run lint
```

### Backend

```bash
cd backend && python -m pytest tests/unit -v
python backend/tests/integration/health_check.py
```

## Работа с API

- backend-роуты находятся в `backend/app/api/`
- сервисная логика — в `backend/app/services/`
- схемы — в `backend/app/schemas/`
- OpenAPI/Swagger/ReDoc — канонический источник endpoint-контрактов
- frontend API facade — `src/lib/api.ts`
- frontend domain clients — `src/lib/api/*`
- frontend TypeScript contract mirror — `src/types/api/*`

При добавлении endpoint:

1. обновите schema/service/router
2. подключите роут в `backend/app/main.py`
3. обновите доменный frontend client/type mirror, если endpoint используется в UI
4. прогоните `npm run test:api-boundaries`, если менялся frontend API слой

## Wildberries

### Где смотреть логику

- интеграции: `backend/app/integrations/wildberries/`
- сервисы: `backend/app/services/`
- классификация операций: `backend/app/utils/wb_parser.py`

### Важно для синхронизации

Для фоновой синхронизации должны работать:

- backend
- Redis
- Celery Worker

Проверка:

```bash
make health
```

## Миграции

```bash
cd backend
alembic revision --autogenerate -m "описание"
alembic upgrade head
alembic downgrade -1
```

## Полезные ссылки

- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Frontend: `http://localhost:9002`
- Индекс документации: `docs/README.md`
