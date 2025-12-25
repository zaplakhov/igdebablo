# Развертывание с Docker

## Предварительные требования

- Docker 20.10+
- Docker Compose 2.0+

## Быстрый старт

### 1. Подготовка

1. Скопируйте файл с переменными окружения:
```bash
cp .env.docker.example .env
```

2. Отредактируйте `.env` файл и укажите:
   - `POSTGRES_PASSWORD` - пароль для PostgreSQL
   - `JWT_SECRET` - секретный ключ для JWT
   - `TELEGRAM_BOT_TOKEN` - токен Telegram бота (если используется)
   - `WB_API_BASE_URL` - URL Wildberries API

### 2. Запуск всех сервисов

```bash
docker-compose up -d
```

Эта команда запустит:
- PostgreSQL базу данных
- Backend API (FastAPI)
- Frontend (Next.js)

### 3. Проверка статуса

```bash
docker-compose ps
```

Все сервисы должны быть в статусе "Up".

### 4. Просмотр логов

```bash
# Все сервисы
docker-compose logs -f

# Только backend
docker-compose logs -f backend

# Только frontend
docker-compose logs -f frontend

# Только postgres
docker-compose logs -f postgres
```

### 5. Остановка

```bash
docker-compose down
```

Для удаления всех данных (включая базу данных):
```bash
docker-compose down -v
```

## Применение миграций

Миграции применяются автоматически при запуске backend контейнера. Если нужно применить вручную:

```bash
docker-compose exec backend alembic upgrade head
```

## Создание новой миграции

```bash
docker-compose exec backend alembic revision --autogenerate -m "описание изменений"
```

## Доступ к сервисам

После запуска сервисы будут доступны:

- **Backend API:** http://localhost:8000
- **API Документация:** http://localhost:8000/docs
- **Frontend:** http://localhost:3000
- **PostgreSQL:** localhost:5432

## Переменные окружения

Все переменные окружения настраиваются в файле `.env`. Основные:

### PostgreSQL
- `POSTGRES_USER` - пользователь БД
- `POSTGRES_PASSWORD` - пароль БД
- `POSTGRES_DB` - имя базы данных

### Backend
- `DATABASE_URL` - автоматически формируется из настроек PostgreSQL
- `JWT_SECRET` - секретный ключ для JWT токенов
- `CORS_ORIGINS` - разрешенные origins для CORS
- `TELEGRAM_BOT_TOKEN` - токен Telegram бота

### Frontend
- `NEXT_PUBLIC_API_URL` - URL backend API

## Пересборка образов

Если изменили код и нужно пересобрать образы:

```bash
# Пересборка всех образов
docker-compose build

# Пересборка конкретного сервиса
docker-compose build backend
docker-compose build frontend

# Пересборка и перезапуск
docker-compose up -d --build
```

## Работа с базой данных

### Подключение к PostgreSQL

```bash
docker-compose exec postgres psql -U postgres -d igdebablo
```

### Резервное копирование

```bash
docker-compose exec postgres pg_dump -U postgres igdebablo > backup.sql
```

### Восстановление из backup

```bash
docker-compose exec -T postgres psql -U postgres igdebablo < backup.sql
```

## Отладка

### Вход в контейнер

```bash
# Backend контейнер
docker-compose exec backend bash

# Frontend контейнер
docker-compose exec frontend sh

# PostgreSQL контейнер
docker-compose exec postgres sh
```

### Проверка логов

```bash
# Последние 100 строк логов backend
docker-compose logs --tail=100 backend

# Логи с фильтрацией
docker-compose logs backend | grep ERROR
```

## Production развертывание

Для production рекомендуется:

1. Использовать отдельный файл `docker-compose.prod.yml`
2. Настроить SSL/TLS (через Nginx или Traefik)
3. Использовать секреты Docker вместо `.env` файла
4. Настроить мониторинг и логирование
5. Использовать managed PostgreSQL вместо контейнера

### Пример production конфигурации

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    environment:
      DATABASE_URL: ${DATABASE_URL}
      JWT_SECRET: ${JWT_SECRET}
      # ... другие переменные
    restart: always
    deploy:
      replicas: 2
      resources:
        limits:
          cpus: '1'
          memory: 1G
```

## Troubleshooting

### Проблема: Контейнер не запускается

```bash
# Проверьте логи
docker-compose logs backend

# Проверьте статус
docker-compose ps
```

### Проблема: База данных не подключается

```bash
# Проверьте, что PostgreSQL запущен
docker-compose ps postgres

# Проверьте логи PostgreSQL
docker-compose logs postgres

# Проверьте переменные окружения
docker-compose exec backend env | grep DATABASE
```

### Проблема: Порт уже занят

Измените порты в `docker-compose.yml`:

```yaml
ports:
  - "8001:8000"  # Вместо 8000:8000
```

### Очистка

```bash
# Остановка и удаление контейнеров
docker-compose down

# Удаление контейнеров, сетей и volumes
docker-compose down -v

# Удаление образов
docker-compose down --rmi all
```

## Полезные команды

```bash
# Перезапуск сервиса
docker-compose restart backend

# Остановка конкретного сервиса
docker-compose stop backend

# Запуск конкретного сервиса
docker-compose start backend

# Просмотр использования ресурсов
docker stats

# Очистка неиспользуемых ресурсов
docker system prune -a
```

