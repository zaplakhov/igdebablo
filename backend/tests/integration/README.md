# Integration scripts

Каталог `backend/tests/integration/` содержит простые smoke/integration-скрипты для ручной проверки локального окружения.

## Основные файлы

- `health_check.py` — проверка PostgreSQL, Redis, Backend, Frontend, Celery Worker и Beat
- `run_all_tests.py` — запуск базового набора integration-проверок
- `test_database.py` — проверка подключения к БД и базовых таблиц
- `test_login.py` — проверка login-потока
- `monitor_sync.py` — вспомогательный мониторинг синхронизации

## Запуск

### Health-check

```bash
python backend/tests/integration/health_check.py
python backend/tests/integration/health_check.py --verbose
python backend/tests/integration/health_check.py --critical-only
python backend/tests/integration/health_check.py --json > health_status.json
python backend/tests/integration/health_check.py --no-color
```

### Все smoke scripts

```bash
python backend/tests/integration/run_all_tests.py
```

### По отдельности

```bash
python backend/tests/integration/test_database.py
python backend/tests/integration/test_login.py
```

## Если проверки падают

Сначала выполните:

```bash
make status
make health
```

Потом проверьте логи:

```bash
tail -f /tmp/backend.log
tail -f /tmp/frontend.log
tail -f /tmp/celery_worker.log
```

## Примечание

Это не полноценный pytest-suite, а набор быстрых сценариев для ручной валидации локальной среды.
