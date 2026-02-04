# Тесты проекта "И где бабло?"

## Описание

Папка `testpy` содержит тесты для проверки работоспособности системы авторизации и базы данных.

## Структура тестов

### `test_login.py`
Тест для проверки функционала авторизации:
- Проверка доступности backend
- Проверка эндпоинта логина
- Проверка получения данных пользователя

### `test_database.py`
Тест для проверки базы данных:
- Проверка подключения к PostgreSQL
- Проверка наличия необходимых таблиц
- Проверка существования пользователя в базе

### `run_all_tests.py`
Главный скрипт для запуска всех тестов

## Запуск тестов

### Запуск всех тестов
```bash
python testpy/run_all_tests.py
```

### Проверка здоровья всех сервисов
```bash
# Базовая проверка
python testpy/health_check.py

# Детальный режим с логами
python testpy/health_check.py --verbose

# Только критически важные сервисы
python testpy/health_check.py --critical-only

# Вывод в JSON формате
python testpy/health_check.py --json > health_status.json

# Отключить цветной вывод
python testpy/health_check.py --no-color
```

### Запуск отдельного теста
```bash
# Тест авторизации
python testpy/test_login.py

# Тест базы данных
python testpy/test_database.py
```

## Устранение неполадок

### Проблема: Backend недоступен
**Ошибка:** `Backend недоступен на http://localhost:8000`

**Решение:**
```bash
# Запустите backend
cd backend
python run.py

# Или через Docker
docker-compose up backend
```

### Проблема: Нет подключения к базе данных
**Ошибка:** `Не удалось подключиться к базе`

**Решение:**
```bash
# Проверьте, что PostgreSQL запущен
# На macOS с Homebrew:
brew services list
brew services start postgresql

# В Docker:
docker ps | grep postgres
docker-compose up -d postgres
```

### Проблема: Отсутствуют таблицы
**Ошибка:** `Отсутствуют таблицы: users, wb_accounts, sales_data`

**Решение:**
```bash
cd backend
alembic upgrade head
```

### Проблема: Пользователь не найден
**Ошибка:** `Пользователь не найден`

**Решение:**
```bash
# Создайте пользователя
cd backend

# Для тестового пользователя andrey-nch@yandex.ru
python scripts/create_admin_simple.py --email andrey-nch@yandex.ru --password test12345

# Или создайте администратора с интерактивным вводом
python scripts/create_admin.py
```

## Проверка работоспособности

### Полный цикл проверки

1. **Запустите все тесты:**
   ```bash
   python testpy/run_all_tests.py
   ```

2. **Если все тесты прошли успешно, запустите frontend:**
   ```bash
   npm run dev
   ```

3. **Откройте в браузере:**
   ```
   http://localhost:9002
   ```

4. **Войдите в систему:**
   - Email: `andrey-nch@yandex.ru`
   - Password: `test12345`

### Диагностика

Если тесты не проходят, выполните следующие шаги:

1. Проверьте переменные окружения в файле `.env`:
   ```bash
   cat .env | grep -E "DATABASE_URL|POSTGRES_"
   ```

2. Проверьте состояние сервисов:
   ```bash
   # Backend
   curl http://localhost:8000/health
   
   # Frontend
   curl http://localhost:9002
   ```

3. Проверьте логи:
   ```bash
   # Логи backend
   tail -f backend/logs/app.log
   
   # Или если запущено напрямую
   # В отдельном терминале
   cd backend && python run.py
   ```

## Добавление новых тестов

Для добавления нового теста:

1. Создайте файл `testpy/test_<название>.py`
2. Реализуйте проверки с понятными сообщениями об успехе/ошибке
3. Добавьте тест в `run_all_tests.py`:
   ```python
   tests = [
       ("test_database.py", "Проверка базы данных"),
       ("test_login.py", "Проверка авторизации"),
       ("test_new.py", "Новое описание"),
   ]
   ```

## Конфигурация

По умолчанию тесты используют следующие параметры:
- Backend URL: `http://localhost:8000`
- Тестовый пользователь: `andrey-nch@yandex.ru`
- Тестовый пароль: `test12345`

Для изменения параметров отредактируйте соответствующие переменные в файлах тестов.
