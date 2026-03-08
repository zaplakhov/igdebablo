# Тестирование

## Что используется сейчас

В проекте есть два основных слоя проверки:

- integration smoke scripts в `backend/tests/integration/`
- unit tests backend через `pytest`

## Быстрый health-check

```bash
python backend/tests/integration/health_check.py
python backend/tests/integration/health_check.py --critical-only
python backend/tests/integration/health_check.py --verbose
```

## Smoke scripts

```bash
python backend/tests/integration/run_all_tests.py
python backend/tests/integration/test_database.py
python backend/tests/integration/test_login.py
```

Эти сценарии удобны для быстрой ручной проверки локального окружения.

## Unit tests backend

```bash
cd backend && python -m pytest tests/unit -v
```

Smoke subset:

```bash
npm run test:unit-smoke
```

## Frontend quality gates

```bash
npm run typecheck
npm run lint
```

## Ручная проверка через Swagger

1. Поднимите локальную среду: `make start`
2. Откройте `http://localhost:8000/docs`
3. Зарегистрируйте или используйте существующего пользователя
4. Получите JWT через `POST /api/auth/login`
5. Проверьте основные endpoints:
   - `GET /api/auth/me`
   - `GET /api/wb/accounts`
   - `GET /api/wb/dashboard`
   - `GET /api/wb/sales`

## Проверка WB-интеграции

- детальный сценарий: `docs/TESTING_WB.md`
- shell-скрипт: `scripts/test_wb_api.sh`
- ручная проверка backend: `backend/test_wb_connection.py`

## Минимальный набор перед merge

```bash
make health
npm run typecheck
npm run lint
cd backend && python -m pytest tests/unit -v
```

## Типовые проблемы

### Health-check не проходит

```bash
make status
make start
```

### Не проходит login smoke test

Проверьте:

- backend отвечает на `http://localhost:8000/health`
- PostgreSQL доступен
- backend использует корректный `.env`

### Не работает синхронизация WB

Проверьте, что запущены Redis и Celery Worker:

```bash
make health
```
