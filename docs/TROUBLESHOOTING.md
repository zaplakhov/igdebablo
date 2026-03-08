# Решение проблем

## Сначала проверьте базу

```bash
make status
make health
```

Если среда не поднимается, чаще всего этого уже достаточно, чтобы понять проблемный сервис.

## Backend найден, но не отвечает

Симптом:

- `status.sh` показывает PID backend
- `/health` не отвечает или уходит в timeout

Решение:

```bash
make stop
make start
```

Текущий `start_all.sh` умеет перезапускать зависший backend автоматически.

Полезно проверить:

```bash
tail -f /tmp/backend.log
curl http://localhost:8000/health
```

## Frontend не открывается

Проверьте:

```bash
tail -f /tmp/frontend.log
curl http://localhost:9002
```

Частые причины:

- зависший старый `next dev`
- сбой Turbopack
- некорректный `NEXT_PUBLIC_API_URL`

Решение:

```bash
make stop
make start
```

## Turbopack panic / Next.js package not found

Это уже встречалось в проекте при локальном запуске. Обычно помогает:

```bash
make stop
make start
```

Если проблема повторяется:

1. проверьте `/tmp/frontend.log`
2. убедитесь, что зависимости установлены: `npm install`
3. убедитесь, что запуск идет из корня проекта

## CORS / Failed to fetch

Проверьте:

- backend доступен на `http://localhost:8000`
- frontend доступен на `http://localhost:9002`
- `NEXT_PUBLIC_API_URL=http://localhost:8000`
- `CORS_ORIGINS` включает `http://localhost:9002`

Быстрая проверка:

```bash
./check_backend.sh
```

## Не работает синхронизация Wildberries

Проверьте, что подняты:

- PostgreSQL
- Redis
- Backend
- Celery Worker

Проверка:

```bash
make health
```

Логи:

```bash
tail -f /tmp/celery_worker.log
tail -f /tmp/backend.log
```

## PostgreSQL или Redis не стартуют

Для локального режима скрипты ожидают системные сервисы:

```bash
brew services start postgresql
brew services start redis
```

Проверка:

```bash
pg_isready -h localhost -U deniszaplakhov
redis-cli ping
```

## Порт занят

```bash
lsof -i :8000
lsof -i :9002
lsof -i :5432
lsof -i :6379
```

Если остался stale-процесс приложения, обычно достаточно полного перезапуска через `make stop` / `make start`.

## Полезные команды

```bash
make status
make health
make logs
tail -f /tmp/backend.log
tail -f /tmp/frontend.log
```
