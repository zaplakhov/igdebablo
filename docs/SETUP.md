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
 # - igdebablo-celery-worker (статус: Up) - для синхронизации данных WB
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
 - Redis (для работы Celery)
 - Celery worker (для асинхронных задач синхронизации)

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

 ### Шаг 2: Установка и запуск Redis

 ```bash
 # Установка Redis (macOS)
 brew install redis
 brew services start redis

 # Проверка работы Redis
 redis-cli ping
 # Должен вернуть: PONG
 ```

 ### Шаг 3: Запуск бэкенда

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
 # Отредактируйте .env, указав правильный DATABASE_URL и REDIS_URL

 # Применение миграций
 alembic upgrade head

 # Запуск сервера (терминал 1)
 python run.py

 # Запуск Celery worker (терминал 2)
 celery -A app.celery_app worker --loglevel=info
 ```

 **Важно:** Для работы синхронизации данных с Wildberries необходимо запустить и бэкенд, и Celery worker.

 ### Шаг 4: Проверка бэкенда

 ```bash
 # В другом терминале
 curl http://localhost:8000/health
 # Ожидаемый ответ: {"status":"healthy"}

 # Проверка API документации
 open http://localhost:8000/docs
 ```

 ### Шаг 5: Запуск фронтенда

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

 ### Проблема: Celery не выполняет задачи

 ```bash
 # 1. Проверьте, что Redis запущен
 docker-compose ps redis
 redis-cli ping
 # Должен вернуть: PONG

 # 2. Проверьте статус Celery worker
 docker-compose ps celery_worker

 # 3. Проверьте логи Celery worker
 docker-compose logs -f celery_worker

 # 4. Перезапустите Celery worker
 docker-compose restart celery_worker
 ```

 ### Проблема: Синхронизация данных Wildberries не работает

 ```bash
 # 1. Проверьте, что бэкенд запущен
 curl http://localhost:8000/health

 # 2. Проверьте, что Celery worker запущен
 docker-compose ps celery_worker

 # 3. Проверьте, что Redis запущен
 redis-cli ping

 # 4. Проверьте статус задач синхронизации
 docker-compose exec backend python -c "
 from app.database import get_db
 from app.models.sync_task import SyncTask
 db = next(get_db())
 task = db.query(SyncTask).order_by(SyncTask.created_at.desc()).first()
 if task:
     print(f'Статус: {task.status}, Прогресс: {task.progress}%')
 "

 # 5. Проверьте логи Celery для ошибок
 docker-compose logs celery_worker | tail -50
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

## Тестирование

### Запуск тестов

```bash
# Переход в директорию backend
cd backend

# Запуск всех unit тестов
python -m pytest tests/unit -v

# Запуск smoke тестов
python -m pytest tests/unit -m unit_smoke -v

# Запуск конкретного теста
python -m pytest tests/unit/test_config.py::test_test_env_bootstrap_order -v
```

### Тестовые переменные окружения

Для запуска тестов требуются следующие обязательные переменные окружения:

**Минимальный набор для тестов:**
```bash
# JWT секрет для тестов (только для CI и локального тестирования, НЕ для production!)
JWT_SECRET=test-secret-for-ci-only-do-not-use-in-production

# Ключ шифрования для тестов
ENCRYPTION_KEY=test-encryption-key-32-bytes-long==
```

**Обратите внимание:**
- Эти значения **НЕ предназначены** для production окружения
- В CI переменные устанавливаются автоматически в `.github/workflows/ci-quality-gates.yml`
- Для локального тестирования переменные устанавливать не нужно - они задаются автоматически в `backend/tests/conftest.py`
- Bootstrap механизм в `conftest.py` гарантирует, что тестовые env vars установлены ДО импорта модулей приложения

**Запуск тестов в CI без явных env vars:**
Тесты запускаются автоматически в GitHub Actions. Если вам нужно запустить тесты в локальном окружении без настроенных env vars, просто запустите pytest - bootstrap в `conftest.py` установит необходимые тестовые значения автоматически.

## Классификация операций Wildberries

 Система автоматически классифицирует все операции от Wildberries в 19 типов:
 - `sale` (Продажа) - ~17.9%
 - `reimbursement` (Возмещение издержек) - ~43.9%
 - `logistics_delivery` (Логистика) - ~23.1%
 - `pvz_reimbursement` (Возмещение за ПВЗ) - ~11.2%
 - `return` (Возврат) - ~0.4%
 - `storage` (Хранение) - ~0.9%
 - `penalty` (Штрафы) - ~0.1%
 - Прочие корректировки и удержания

 Подробнее о классификации см. [WB_CLASSIFICATION.md](WB_CLASSIFICATION.md)
 
 ### Пересинхронизация данных

 Если нужно пересинхронизировать данные (например, после обновления классификации):
 
 **Через API (админ):**
 ```bash
 curl -X POST "http://localhost:8000/api/wb/resync-period?date_from=2024-01-29&date_to=2025-12-25" \
   -H "Authorization: Bearer <admin_token>"
 ```
 
 **Прямое удаление и перезагрузка:**
 ```bash
 # Удаление данных из БД
 docker-compose exec backend python -c "
 from app.database import get_db
 from app.models.sales_data import SalesData
 db = next(get_db())
 db.query(SalesData).delete()
 db.commit()
 "
 
 # Сброс флага синхронизации
 docker-compose exec backend python -c "
 from app.database import get_db
 from app.models.wb_account import WBAccount
 db = next(get_db())
 db.query(WBAccount).update({'is_fully_synced': False, 'last_sync_at': None})
 db.commit()
 "
 
 # Перезапуск Celery worker для синхронизации
 docker-compose restart celery_worker
 ```
 
 ### Проверка классификации
 
 ```bash
 # Проверка полноты классификации
 docker-compose exec backend python -c "
 from app.database import get_db
 from app.models.sales_data import SalesData
 from sqlalchemy import text
 db = next(get_db())
 result = db.execute(text('''
     SELECT 
         COUNT(*) as total,
         COUNT(CASE WHEN operation_type IS NOT NULL AND operation_type != '' THEN 1 END) as has_operation_type
     FROM sales_data
 '''))
 row = result.fetchone()
 print(f'Всего записей: {row[0]}')
 print(f'Классифицировано: {row[1]} ({row[1]/row[0]*100:.1f}%)')
 "
 ```
 
 Подробнее см. [README.md](README.md) и [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)
 

