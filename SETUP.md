# 🚀 Инструкция по запуску сервиса

## Быстрая проверка статуса

### Проверка всех сервисов одной командой

```bash
# Проверка Docker контейнеров
docker-compose ps

# Проверка бэкенда
curl http://localhost:8000/health

# Проверка фронтенда (должен быть запущен локально)
curl http://localhost:9002
```

## Вариант 1: Запуск через Docker (рекомендуется)

### Шаг 1: Подготовка

```bash
# Создайте файл .env (если его нет)
cp .env.docker.example .env 2>/dev/null || echo "Файл .env уже существует"

# Проверьте, что порты свободны
lsof -i :8000  # Бэкенд
lsof -i :9002  # Фронтенд
lsof -i :5433  # PostgreSQL (Docker)
```

### Шаг 2: Запуск бэкенда и БД

```bash
# Запуск всех сервисов (PostgreSQL, Redis, Backend, Celery)
docker-compose up -d

# Проверка статуса
docker-compose ps

# Должны быть запущены:
# - igdebablo-postgres (статус: Up)
# - igdebablo-redis (статус: Up)
# - igdebablo-backend (статус: Up)
# - igdebablo-celery-worker (статус: Up)
# - igdebablo-celery-beat (статус: Up)
```

### Шаг 3: Проверка бэкенда

```bash
# Проверка health endpoint
curl http://localhost:8000/health
# Ожидаемый ответ: {"status":"healthy"}

# Проверка API документации
open http://localhost:8000/docs
# или
curl http://localhost:8000/docs

# Просмотр логов бэкенда
docker-compose logs -f backend
```

### Шаг 4: Запуск фронтенда

```bash
# Установка зависимостей (если еще не установлены)
npm install

# Создание .env.local (если его нет)
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Запуск dev сервера
npm run dev
```

### Шаг 5: Проверка фронтенда

```bash
# Откройте в браузере
open http://localhost:9002
# или проверьте через curl
curl http://localhost:9002
```

## Вариант 2: Локальный запуск (без Docker)

### Предварительные требования

- Python 3.10+
- Node.js 18+
- PostgreSQL 12+ (должен быть запущен локально)

### Шаг 1: Запуск PostgreSQL

```bash
# Проверка, что PostgreSQL запущен
pg_isready

# Если не запущен (macOS)
brew services start postgresql@15

# Если не запущен (Linux)
sudo systemctl start postgresql

# Создание базы данных (если еще не создана)
createdb igdebablo
```

### Шаг 2: Запуск бэкенда

```bash
cd backend

# Активация виртуального окружения
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows

# Установка зависимостей (если нужно)
pip install -r requirements.txt

# Настройка .env
cp .env.example .env
# Отредактируйте .env, указав правильный DATABASE_URL

# Применение миграций
alembic upgrade head

# Запуск сервера
python run.py
```

### Шаг 3: Проверка бэкенда

```bash
# В другом терминале
curl http://localhost:8000/health
# Ожидаемый ответ: {"status":"healthy"}

# Проверка API документации
open http://localhost:8000/docs
```

### Шаг 4: Запуск фронтенда

```bash
# В корне проекта
npm install

# Создание .env.local
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Запуск
npm run dev
```

## Диагностика проблем

### Проблема: Бэкенд не запускается

```bash
# 1. Проверьте логи Docker
docker-compose logs backend

# 2. Проверьте, что PostgreSQL доступен
docker-compose exec postgres psql -U postgres -c "SELECT 1;"

# 3. Проверьте переменные окружения
docker-compose exec backend env | grep DATABASE

# 4. Перезапустите бэкенд
docker-compose restart backend

# 5. Если не помогло, пересоберите
docker-compose up -d --build backend
```

### Проблема: Фронтенд не подключается к бэкенду

```bash
# 1. Проверьте, что бэкенд запущен
curl http://localhost:8000/health

# 2. Проверьте .env.local
cat .env.local
# Должно быть: NEXT_PUBLIC_API_URL=http://localhost:8000

# 3. Проверьте CORS настройки в бэкенде
docker-compose exec backend env | grep CORS
# Должно содержать: http://localhost:9002

# 4. Перезапустите фронтенд
# Остановите (Ctrl+C) и запустите снова
npm run dev
```

### Проблема: База данных не подключается

```bash
# 1. Проверьте статус PostgreSQL
docker-compose ps postgres

# 2. Проверьте логи PostgreSQL
docker-compose logs postgres

# 3. Проверьте подключение
docker-compose exec postgres psql -U postgres -d igdebablo -c "SELECT 1;"

# 4. Проверьте переменные окружения
docker-compose exec backend env | grep DATABASE_URL
```

### Проблема: Порт занят

```bash
# Проверьте, что занимает порт
lsof -i :8000  # Бэкенд
lsof -i :9002  # Фронтенд
lsof -i :5433  # PostgreSQL

# Остановите процесс или измените порт в docker-compose.yml
```

## Полезные команды для мониторинга

### Просмотр логов

```bash
# Все сервисы
docker-compose logs -f

# Только бэкенд
docker-compose logs -f backend

# Только PostgreSQL
docker-compose logs -f postgres

# Только Celery
docker-compose logs -f celery_worker
docker-compose logs -f celery_beat
```

### Проверка статуса

```bash
# Статус всех контейнеров
docker-compose ps

# Использование ресурсов
docker stats

# Проверка здоровья API
watch -n 2 'curl -s http://localhost:8000/health'
```

### Остановка и перезапуск

```bash
# Остановка всех сервисов
docker-compose down

# Остановка только бэкенда
docker-compose stop backend

# Перезапуск бэкенда
docker-compose restart backend

# Перезапуск всех сервисов
docker-compose restart

# Полная пересборка и перезапуск
docker-compose up -d --build
```

## Быстрая проверка работоспособности

### Скрипт для проверки всех сервисов

```bash
#!/bin/bash
echo "🔍 Проверка сервисов..."

# Проверка Docker
if docker-compose ps | grep -q "Up"; then
    echo "✅ Docker контейнеры запущены"
else
    echo "❌ Docker контейнеры не запущены"
fi

# Проверка бэкенда
if curl -s http://localhost:8000/health | grep -q "healthy"; then
    echo "✅ Бэкенд работает"
else
    echo "❌ Бэкенд не отвечает"
fi

# Проверка фронтенда
if curl -s http://localhost:9002 > /dev/null; then
    echo "✅ Фронтенд работает"
else
    echo "❌ Фронтенд не отвечает"
fi

# Проверка PostgreSQL
if docker-compose exec -T postgres psql -U postgres -c "SELECT 1;" > /dev/null 2>&1; then
    echo "✅ PostgreSQL работает"
else
    echo "❌ PostgreSQL не отвечает"
fi
```

Сохраните как `check-services.sh`, сделайте исполняемым и запустите:
```bash
chmod +x check-services.sh
./check-services.sh
```

## Следующие шаги после запуска

1. **Откройте API документацию:** http://localhost:8000/docs
2. **Зарегистрируйте пользователя:** `POST /api/auth/register`
3. **Войдите в систему:** `POST /api/auth/login`
4. **Подключите аккаунт Wildberries:** `POST /api/wb/accounts`
5. **Откройте фронтенд:** http://localhost:9002

Подробнее см. [README.md](README.md) и [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)

