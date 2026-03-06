# Idempotency и Distributed Lock для Sync Задач

## Обзор

Этот модуль обеспечивает идемпотентность и координацию синхронизации данных Wildberries с помощью:

1. **Idempotency Store** - Хранение результатов выполнения операций в PostgreSQL
2. **Distributed Lock** - Распределенная блокировка на основе Redis

## Компоненты

### 1. Idempotency Store (`app/services/idempotency_store.py`)

Предоставляет механизм для предотвращения дублирования при повторных запусках одних и тех же операций.

**Основные методы:**

- `generate_idempotency_key()` - Генерация детерминированного ключа
- `get_or_create_record()` - Получение или создание записи идемпотентности
- `update_record_status()` - Обновление статуса выполнения
- `check_duplicate_operation()` - Проверка на дублирующую операцию

**Idempotency Key:**

Формат: `{task_type}:{wb_account_id}:{date_from}:{date_to}`

Хешируется с SHA256 для создания компактного и безопасного ключа.

### 2. Distributed Lock (`app/services/distributed_lock.py`)

Обеспечивает сериализацию конкурирующих запусков синхронизации.

**Основные методы:**

- `acquire()` - Получение блокировки с TTL
- `release()` - Освобождение блокировки (с проверкой токена)
- `extend()` - Продление блокировки
- `is_locked()` - Проверка состояния блокировки
- `lock_context()` - Контекст-менеджер для безопасного использования

**Lock Key:**

Формат: `lock:sync:{task_type}:{wb_account_id}:{date_from}:{date_to}`

**TTL:** 30 минут для инкрементной синхронизации, 1 час для полной истории

### 3. Idempotency Record Model (`app/models/idempotency_record.py`)

Модель SQLAlchemy для хранения записей идемпотентности.

**Поля:**

- `idempotency_key` - Уникальный идентификатор операции
- `task_type` - Тип задачи (full_history, incremental, period)
- `wb_account_id` - ID аккаунта WB
- `date_from`, `date_to` - Период синхронизации
- `status` - Статус выполнения (pending, in_progress, completed, failed)
- `result` - Результат выполнения (JSON)
- `records_processed`, `records_imported` - Статистика
- `error_message` - Сообщение об ошибке
- `started_at`, `completed_at` - Метки времени
- `expires_at` - Время истечения записи (30 дней по умолчанию)

## Использование в Sync Задачах

### wb_history_sync.py

```python
# 1. Проверка идемпотентности
is_duplicate, existing_record = IdempotencyStore.check_duplicate_operation(
    db, task_type, wb_account_id, start_date, end_date
)

if is_duplicate:
    # Операция уже выполнена или выполняется
    return

# 2. Создание записи идемпотентности
idempotency_record, is_new = IdempotencyStore.get_or_create_record(
    db, task_type, wb_account_id, start_date, end_date
)

# 3. Получение distributed lock
lock = get_distributed_lock()
lock_token = lock.acquire(
    lock_key=f"full_history:{wb_account_id}:{start_date}:{end_date}",
    ttl=3600,  # 1 час
    timeout=60
)

try:
    # 4. Выполнение синхронизации
    # ...
finally:
    # 5. Обновление статуса
    IdempotencyStore.update_record_status(
        db, idempotency_record.idempotency_key,
        "completed",
        result={"records_imported": records_imported}
    )

    # 6. Освобождение блокировки
    if lock and lock_token:
        lock.release(lock_key, lock_token)
```

### API Endpoint (`app/api/wb/sync.py`)

```python
# Проверка идемпотентности перед запуском задачи
is_duplicate, existing_record = IdempotencyStore.check_duplicate_operation(
    db, "incremental", account.id, date_from, date_to
)

if is_duplicate:
    # Пропускаем запуск, если операция уже выполнена
    return {"skipped": True, "reason": "already_completed"}

# Запускаем задачу Celery
sync_wb_incremental.delay(task_id, account_id, date_from)
```

## Преимущества

### Idempotency

- **Безопасные retry:** Повторный запуск не создает дубликатов
- **Результаты выполнения:** Хранятся для быстрого доступа
- **Детерминированные ключи:** Основаны на параметрах операции

### Distributed Lock

- **Сериализация конкурирующих запусков:** Предотвращает гонки
- **TTL:** Автоматическое освобождение при сбое
- **Контекст-менеджер:** Безопасное использование блокировки

## Migration

Для создания таблицы idempotency_records примените миграцию:

```bash
cd backend
alembic upgrade head
```

Или конкретную миграцию:

```bash
alembic upgrade create_idempotency_table
```

## Тестирование

### Тестирование Idempotency

```python
# Тест: повторный запуск не создает дубликатов
task1 = sync_wb_full_history_impl(task_id, wb_account_id, date_from, date_to)
# ... выполнение ...
result1 = task1.result

task2 = sync_wb_full_history_impl(task_id, wb_account_id, date_from, date_to)
# ... пропускается, т.к. запись уже существует ...
assert task2.status == "skipped"
```

### Тестирование Distributed Lock

```python
# Тест: конкурирующие запуски сериализуются
lock1 = get_distributed_lock()
lock2 = get_distributed_lock()

token1 = lock1.acquire("test_lock", ttl=60, timeout=1)
token2 = lock2.acquire("test_lock", ttl=60, timeout=1)

assert token1 is not None  # Первый получает блокировку
assert token2 is None  # Второй не получает (timeout)

lock1.release("test_lock", token1)
```

## Мониторинг

### Проверка активных блокировок

```python
redis_client = get_cache_client()
lock = DistributedLock(redis_client)

# Проверка состояния блокировки
is_locked = lock.is_locked("full_history:123:2024-01-01:2024-01-31")

# Получение TTL
ttl = lock.get_ttl("full_history:123:2024-01-01:2024-01-31")
```

### Проверка истории операций

```python
# Получение записи по ключу
record = IdempotencyStore.get_record(db, idempotency_key)

if record:
    print(f"Status: {record.status}")
    print(f"Records imported: {record.records_imported}")
    print(f"Started at: {record.started_at}")
    print(f"Completed at: {record.completed_at}")
```

## Обслуживание

### Очистка устаревших записей

Запускайте периодически для очистки старых записей (например, через Celery Beat):

```python
from app.services.idempotency_store import IdempotencyStore

# Удаление записей старше 30 дней
deleted = IdempotencyStore.cleanup_expired_records(db, days_old=30)
print(f"Удалено {deleted} устаревших записей")
```

## Ограничения

- **Redis требуется:** Distributed lock требует работающего Redis. Если Redis недоступен, блокировка будет отключена.
- **TTL:** Если задача выполняется дольше TTL, блокировка истечет и может начаться конкурирующий запуск.
- **Очистка:** Старые записи нужно периодически удалять вручную.

## Best Practices

1. **Всегда используйте контекст-менеджер** для безопасного освобождения блокировки
2. **Устанавливайте адекватный TTL** на основе ожидаемого времени выполнения
3. **Обновляйте статус записи** при успешном и неуспешном завершении
4. **Проверяйте идемпотентность** перед запуском операции в API endpoints
5. **Очищайте старые записи** для предотвращения роста таблицы

## Troubleshooting

### Операция выполняется слишком долго

Увеличьте TTL блокировки:

```python
lock.acquire(lock_key, ttl=7200)  # 2 часа вместо 30 минут
```

### Блокировка не освобождается

Проверьте, что `finally` блок корректно освобождает блокировку:

```python
finally:
    if lock and lock_token:
        lock.release(lock_key, lock_token)
```

### Операция пропускается, но должна выполняться

Проверьте статус существующей записи:

```python
record = IdempotencyStore.get_record(db, idempotency_key)
if record.status == "failed":
    # Можно повторить операцию
```
