# Настройка и запуск

Этот документ описывает актуальный запуск проекта для локальной разработки и ручной диагностики.

## Рекомендуемый способ

Для локальной разработки используйте:

```bash
npm install
make start
make status
```

Именно этот путь соответствует текущим локальным скриптам проекта.

## Предварительные требования

Локально должны быть доступны:

- Node.js 20+
- Python 3.12+
- PostgreSQL 15+
- Redis 7+
- `brew` для автозапуска PostgreSQL/Redis на macOS

## Файлы окружения

### Frontend

В корне проекта:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Обычно используется `.env.local`.

### Backend

В директории `backend/`:

```bash
cp backend/.env.example backend/.env
```

Минимально проверьте:

- `DATABASE_URL`
- `REDIS_URL`
- `JWT_SECRET`
- `CORS_ORIGINS`
- `ENCRYPTION_KEY`, если используется шифрование WB-токенов в текущем окружении

## Локальный запуск через скрипты

### Полный запуск

```bash
make start
```

или

```bash
./start_all.sh
```

Что делает скрипт:

1. Проверяет здоровье критичных сервисов
2. Проверяет PostgreSQL и Redis
3. Перезапускает зависшие backend/frontend процессы, если они найдены
4. Запускает backend, Celery Worker, Celery Beat и frontend
5. Выполняет финальный health-check

### Проверка состояния

```bash
make status
make health
```

### Остановка

```bash
make stop
```

или интерактивно:

```bash
make stop-interactive
```

## Ручной запуск по компонентам

### Backend

```bash
cd backend

if [ -d .venv ]; then
  source .venv/bin/activate
else
  source venv/bin/activate
fi

pip install -r requirements.txt
alembic upgrade head
python run.py
```

### Celery Worker

```bash
cd backend

if [ -d .venv ]; then
  source .venv/bin/activate
else
  source venv/bin/activate
fi

celery -A app.celery_app worker --loglevel=info
```

### Celery Beat

```bash
cd backend

if [ -d .venv ]; then
  source .venv/bin/activate
else
  source venv/bin/activate
fi

celery -A app.celery_app beat --loglevel=info
```

### Frontend

```bash
npm install
npm run dev
```

## Локальные URL

- Frontend: `http://localhost:9002`
- Backend API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Логи локальных сервисов

- Backend: `/tmp/backend.log`
- Celery Worker: `/tmp/celery_worker.log`
- Celery Beat: `/tmp/celery_beat.log`
- Frontend: `/tmp/frontend.log`

## Health-check и тесты

### Быстрая проверка среды

```bash
python backend/tests/integration/health_check.py
python backend/tests/integration/health_check.py --critical-only
```

### Integration smoke scripts

```bash
python backend/tests/integration/run_all_tests.py
python backend/tests/integration/test_database.py
python backend/tests/integration/test_login.py
```

### Unit tests backend

```bash
cd backend && python -m pytest tests/unit -v
```

## Docker

`docker-compose.yml` в текущей версии больше подходит для containerized/deployment-сценариев. Для локальной ежедневной разработки поддерживаемый путь — запуск через `make start` и локальные сервисы.

Если нужен Docker-стек, см. `DOCKER.md`.

## Частые проблемы

### Backend process найден, но API не отвечает

Обычно это зависший старый процесс. Используйте:

```bash
make start
```

Текущая версия `start_all.sh` умеет находить и перезапускать такой backend.

### Frontend падает с Turbopack error

Смотрите `/tmp/frontend.log`. Частая причина — проблемы с root resolution или битым dev-процессом. Обычно помогает:

```bash
make stop
make start
```

### Не работает синхронизация WB

Проверьте, что запущены:

- backend
- Redis
- Celery Worker

И выполните:

```bash
make health
```

## Дополнительно

- `SCRIPTS.md` — все команды управления
- `DEVELOPMENT.md` — процесс разработки
- `TROUBLESHOOTING.md` — более подробная диагностика
