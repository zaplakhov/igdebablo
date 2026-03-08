# Быстрый старт

Самый быстрый и актуальный путь для локальной разработки — запуск через локальные скрипты и `Makefile`.

## За 3 шага

### 1. Установите frontend-зависимости

```bash
npm install
```

### 2. Поднимите локальные сервисы

```bash
make start
```

Скрипт проверит и при необходимости поднимет:

- PostgreSQL
- Redis
- Backend API
- Celery Worker
- Celery Beat
- Frontend

### 3. Проверьте состояние

```bash
make status
make health
```

## Что должно открываться

- Frontend: `http://localhost:9002`
- Backend API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`

## Если нужен только backend

```bash
make backend
```

## Если нужен только frontend

```bash
make frontend
```

## Остановка

```bash
make stop
```

## Важно

- backend-скрипты используют `backend/.venv`, а если его нет — `backend/venv`
- frontend dev server работает на `9002`
- для задач синхронизации Wildberries нужен работающий Celery Worker

## Дальше

- подробная настройка: `SETUP.md`
- команды и логи: `SCRIPTS.md`
- решение проблем: `TROUBLESHOOTING.md`
