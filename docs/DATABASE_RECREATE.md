# Пересоздание базы данных

Инструкция по пересозданию базы данных после переименования проекта с `wb-ease`/`wb_ease` на `igdebablo`.

## ⚠️ ВАЖНО: Резервное копирование

Перед пересозданием базы данных **обязательно** создайте резервную копию, если у вас есть важные данные:

```bash
# Если используете Docker
docker-compose exec postgres pg_dump -U postgres wb_ease > backup_wb_ease_$(date +%Y%m%d_%H%M%S).sql

# Если используете локальный PostgreSQL
pg_dump -U postgres wb_ease > backup_wb_ease_$(date +%Y%m%d_%H%M%S).sql
```

## Способ 1: Пересоздание через Docker (рекомендуется)

### Шаг 1: Остановка контейнеров

```bash
docker-compose down
```

### Шаг 2: Удаление старого volume с данными (⚠️ Удалит все данные!)

```bash
# Проверьте список volumes
docker volume ls | grep postgres

# Удалите volume с данными (замените на актуальное имя)
docker volume rm igdebablo_postgres_data
# или
docker volume rm <имя_проекта>_postgres_data
```

### Шаг 3: Обновление конфигурации

Убедитесь, что в `docker-compose.yml` указано правильное имя базы данных:

```yaml
POSTGRES_DB: ${POSTGRES_DB:-igdebablo}
```

И в `backend/app/config.py`:

```python
DATABASE_URL: str = "postgresql://user:password@localhost:5432/igdebablo"
```

### Шаг 4: Запуск и применение миграций

```bash
# Запуск контейнеров
docker-compose up -d

# Применение миграций (если не применяются автоматически)
docker-compose exec backend alembic upgrade head
```

### Шаг 5: Проверка

```bash
# Подключение к базе данных
docker-compose exec postgres psql -U postgres -d igdebablo

# Проверка таблиц
\dt

# Выход
\q
```

## Способ 2: Пересоздание локальной базы данных

### Шаг 1: Остановка приложения

Остановите все процессы, использующие базу данных.

### Шаг 2: Удаление старой базы данных

```bash
# Подключение к PostgreSQL
psql -U postgres

# Удаление старой базы данных
DROP DATABASE IF EXISTS wb_ease;

# Создание новой базы данных
CREATE DATABASE igdebablo;

# Выход
\q
```

### Шаг 3: Обновление .env файла

Убедитесь, что в `backend/.env` указан правильный `DATABASE_URL`:

```env
DATABASE_URL=postgresql://user:password@localhost:5432/igdebablo
```

### Шаг 4: Применение миграций

```bash
cd backend
source .venv/bin/activate 2>/dev/null || source venv/bin/activate
alembic upgrade head
```

### Шаг 5: Проверка

```bash
# Подключение к базе данных
psql -U postgres -d igdebablo

# Проверка таблиц
\dt

# Выход
\q
```

## Способ 3: Миграция данных из старой базы

Если нужно перенести данные из старой базы `wb_ease` в новую `igdebablo`:

### Шаг 1: Создание резервной копии

```bash
pg_dump -U postgres wb_ease > backup_wb_ease.sql
```

### Шаг 2: Создание новой базы данных

```bash
createdb -U postgres igdebablo
```

### Шаг 3: Восстановление данных

```bash
# Восстановление структуры и данных
psql -U postgres -d igdebablo < backup_wb_ease.sql
```

### Шаг 4: Применение миграций (если нужно)

```bash
cd backend
source .venv/bin/activate 2>/dev/null || source venv/bin/activate
alembic upgrade head
```

## Проверка корректности переименования

После пересоздания базы данных проверьте:

1. ✅ Имя базы данных: `igdebablo` (не `wb_ease`)
2. ✅ Конфигурация в `docker-compose.yml` использует `igdebablo`
3. ✅ Конфигурация в `backend/app/config.py` использует `igdebablo`
4. ✅ Переменная окружения `DATABASE_URL` указывает на `igdebablo`
5. ✅ Все таблицы созданы: `\dt` в psql показывает список таблиц
6. ✅ Приложение подключается к базе данных без ошибок

## Проблемы и решения

### Ошибка: "database does not exist"

Убедитесь, что база данных создана:
```bash
# Docker
docker-compose exec postgres psql -U postgres -c "CREATE DATABASE igdebablo;"

# Локально
createdb -U postgres igdebablo
```

### Ошибка: "relation does not exist"

Примените миграции:
```bash
docker-compose exec backend alembic upgrade head
# или
cd backend && alembic upgrade head
```

### Ошибка подключения

Проверьте `DATABASE_URL` в конфигурации и переменных окружения:
```bash
# Docker
docker-compose exec backend env | grep DATABASE_URL

# Локально
cat backend/.env | grep DATABASE_URL
```

## Следующие шаги

После успешного пересоздания базы данных:

1. Создайте первого администратора (см. [ADMIN_SETUP.md](ADMIN_SETUP.md))
2. Проверьте работу API через Swagger UI: http://localhost:8000/docs
3. Протестируйте основные функции приложения



