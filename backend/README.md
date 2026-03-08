# Backend

FastAPI backend для проекта `И где бабло?`.

## Быстрый запуск

```bash
cd backend

if [ -d .venv ]; then
  source .venv/bin/activate
else
  python3 -m venv .venv
  source .venv/bin/activate
fi

pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python run.py
```

Backend будет доступен на `http://localhost:8000`.

## Celery

### Worker

```bash
cd backend
source .venv/bin/activate 2>/dev/null || source venv/bin/activate
celery -A app.celery_app worker --loglevel=info
```

### Beat

```bash
cd backend
source .venv/bin/activate 2>/dev/null || source venv/bin/activate
celery -A app.celery_app beat --loglevel=info
```

## Миграции

```bash
cd backend
alembic revision --autogenerate -m "описание"
alembic upgrade head
alembic downgrade -1
```

## Тесты

```bash
cd backend && python -m pytest tests/unit -v
python tests/integration/health_check.py
python tests/integration/run_all_tests.py
```

## Документация API

- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
