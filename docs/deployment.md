# Руководство по развертыванию

## Production развертывание

### Требования

- Docker и Docker Compose
- PostgreSQL 15+
- Redis 7+
- Минимум 2GB RAM
- Минимум 10GB свободного места на диске

### Подготовка

1. **Клонирование репозитория:**
```bash
git clone <repository-url>
cd igdebablo
```

2. **Настройка переменных окружения:**
```bash
cp .env.example .env
# Отредактируйте .env файл с production значениями
```

**Критичные переменные для production:**
```env
# Безопасность
JWT_SECRET=<strong-random-secret>
ENCRYPTION_KEY=<fernet-key-base64>
DEBUG=False

# База данных
DATABASE_URL=postgresql://user:password@postgres:5432/igdebablo

# Redis
REDIS_URL=redis://redis:6379/0

# CORS (укажите ваш домен)
CORS_ORIGINS=https://yourdomain.com

# Мониторинг (опционально)
SENTRY_DSN=<your-sentry-dsn>
```

3. **Генерация ключа шифрования:**
```bash
cd backend
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Добавьте результат в ENCRYPTION_KEY
```

### Развертывание с Docker Compose

1. **Сборка и запуск:**
```bash
docker-compose up -d --build
```

2. **Проверка статуса:**
```bash
docker-compose ps
docker-compose logs -f backend
```

3. **Применение миграций:**
```bash
docker-compose exec backend alembic upgrade head
```

  4. **Создание администратора:**
  ```bash
  docker-compose exec backend python create_admin.py
  ```

  ### Telegram Bot

  Telegram бот запускается автоматически как часть стека, если задана переменная `TELEGRAM_BOT_TOKEN`.

  #### Переменные окружения

  - `TELEGRAM_BOT_TOKEN` — токен от BotFather (обязательно для работы бота)
  - `TELEGRAM_WEBHOOK_SECRET` — секрет для webhook (опционально)
  - `TELEGRAM_BOT_USERNAME` — имя бота (по умолчанию: `@igdebablo_bot`)

  #### Проверка работы

  После деплоя проверьте:

  ```bash
  # Проверка статуса сервиса
  docker-compose ps | grep telegram_bot

  # Проверка логов
  docker-compose logs telegram_bot --tail 50
  ```

  Бот должен быть в статусе `Up` и в логах должно быть:

  ```
  Telegram бот запущен и ожидает сообщения
  ```

  Если бот не запускается, проверьте:
  1. Задана ли переменная `TELEGRAM_BOT_TOKEN` в `.env`
  2. Нет ли ошибок в логах: `docker-compose logs telegram_bot --tail 100`

  #### Использование бота

  1. Получите токен у @BotFather
  2. Добавьте `TELEGRAM_BOT_TOKEN` в `.env`
  3. Перезапустите стек: `docker-compose up -d telegram_bot`
  4. Сгенерируйте код привязки через API
  5. Отправьте код боту `@igdebablo_bot`

  ### Настройка Nginx (Reverse Proxy)

Пример конфигурации Nginx:

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    
    # Редирект на HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com;
    
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    
    # Backend API
    location /api/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # Frontend
    location / {
        proxy_pass http://localhost:9002;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Мониторинг и логи

**Просмотр логов:**
```bash
# Все сервисы
docker-compose logs -f

# Только backend
docker-compose logs -f backend

# Только Celery
docker-compose logs -f celery_worker
```

**Health checks:**
```bash
curl http://localhost:8000/health
```

### Резервное копирование

**База данных:**
```bash
# Создание бэкапа
docker-compose exec postgres pg_dump -U postgres igdebablo > backup_$(date +%Y%m%d).sql

# Восстановление
docker-compose exec -T postgres psql -U postgres igdebablo < backup_20250101.sql
```

**Redis:**
```bash
# Redis данные сохраняются автоматически в volume
docker-compose exec redis redis-cli SAVE
```

### Обновление

1. **Остановка сервисов:**
```bash
docker-compose down
```

2. **Обновление кода:**
```bash
git pull
```

3. **Применение миграций:**
```bash
docker-compose up -d
docker-compose exec backend alembic upgrade head
```

4. **Перезапуск:**
```bash
docker-compose restart
```

## Оптимизация для Production

### PostgreSQL

```sql
-- Настройки для production (в postgresql.conf)
shared_buffers = 256MB
effective_cache_size = 1GB
maintenance_work_mem = 64MB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
default_statistics_target = 100
random_page_cost = 1.1
effective_io_concurrency = 200
work_mem = 4MB
min_wal_size = 1GB
max_wal_size = 4GB
```

### Redis

```conf
# redis.conf
maxmemory 256mb
maxmemory-policy allkeys-lru
```

### Backend

- Увеличьте `pool_size` в `database.py` для production
- Настройте `SENTRY_DSN` для мониторинга ошибок
- Включите `DEBUG=False` в production

## Troubleshooting

### Проблема: Высокая нагрузка на БД

**Решение:**
- Проверьте использование индексов: `EXPLAIN ANALYZE` для медленных запросов
- Увеличьте `pool_size` в настройках БД
- Включите кэширование Redis

### Проблема: Медленная синхронизация

**Решение:**
- Убедитесь, что используется bulk операции
- Проверьте количество Celery workers
- Увеличьте `BULK_BATCH_SIZE` в задачах синхронизации

### Проблема: Ошибки памяти

**Решение:**
- Уменьшите `BULK_BATCH_SIZE`
- Увеличьте лимиты памяти для контейнеров
- Проверьте утечки памяти в коде
