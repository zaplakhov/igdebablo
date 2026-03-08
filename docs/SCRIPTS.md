# Скрипты и команды управления

## Рекомендуемый интерфейс

Для повседневной работы используйте `Makefile`:

```bash
make help
```

Доступные актуальные команды:

```bash
make start
make stop
make stop-interactive
make status
make restart
make logs
make backend
make frontend
make health
```

## Shell-скрипты

### `./start_all.sh`

Запускает локальное окружение целиком:

- PostgreSQL
- Redis
- Backend API
- Celery Worker
- Celery Beat
- Frontend

Особенности текущей версии:

- проверяет HTTP-доступность сервисов с таймаутом
- умеет перезапускать зависшие backend/frontend процессы
- использует `backend/.venv`, затем `backend/venv`
- пишет логи в `/tmp`

Запуск:

```bash
./start_all.sh
```

### `./stop_all.sh`

Останавливает локальные процессы приложения:

- backend
- celery worker
- celery beat
- frontend

Опционально предлагает остановить PostgreSQL и Redis.

```bash
./stop_all.sh
```

### `./status.sh`

Показывает:

- статус HTTP-сервисов
- PID процессов
- uptime
- размеры логов
- итоговую сводку по всем сервисам

```bash
./status.sh
```

### `./start_backend.sh`

Запускает только backend вручную, используя `backend/.venv` или `backend/venv`.

```bash
./start_backend.sh
```

### `./check_health.sh`

Быстрая обертка для проверки среды перед разработкой.

### `./check_backend.sh`

Отладочный скрипт для ручной проверки backend и CORS.

## Логи

- Backend: `/tmp/backend.log`
- Celery Worker: `/tmp/celery_worker.log`
- Celery Beat: `/tmp/celery_beat.log`
- Frontend: `/tmp/frontend.log`

Просмотр:

```bash
tail -f /tmp/backend.log
tail -f /tmp/celery_worker.log
tail -f /tmp/celery_beat.log
tail -f /tmp/frontend.log
```

## Полезные сценарии

### Полный локальный запуск

```bash
npm install
make start
make status
```

### Только backend

```bash
make backend
```

### Только frontend

```bash
make frontend
```

### Быстрая диагностика

```bash
make health
./status.sh
```

## Если сервис завис

Обычно достаточно:

```bash
make stop
make start
```

`start_all.sh` в текущей версии сам перезапускает найденные stale-процессы backend/frontend.
