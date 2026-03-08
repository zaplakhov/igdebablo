# Быстрый старт с Docker

## Когда использовать этот сценарий

Этот сценарий нужен, если вы хотите поднять compose-стек контейнеров. Для обычной локальной разработки все еще рекомендуется `make start`.

## Шаги

### 1. Подготовьте `.env`

```bash
cp .env.example .env
```

Проверьте значения минимум для:

- `POSTGRES_PASSWORD`
- `JWT_SECRET`
- `NEXT_PUBLIC_API_URL`
- `CORS_ORIGINS`

### 2. Поднимите стек

```bash
docker-compose up -d
docker-compose ps
```

### 3. Проверьте логи

```bash
docker-compose logs -f backend
docker-compose logs -f celery_worker
```

## Ограничение текущего compose

В текущей версии `docker-compose.yml` не используется как основной dev-стек с опубликованными наружу локальными портами по умолчанию. Поэтому для работы через браузер на `localhost` проще и правильнее использовать локальный запуск:

```bash
make start
```

## Остановка

```bash
docker-compose down
```

## Дополнительно

- подробности: `DOCKER.md`
- локальная разработка: `SETUP.md`
