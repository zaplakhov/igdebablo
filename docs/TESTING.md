# Руководство по тестированию

## Тестирование с реальным токеном Wildberries

### Вариант 1: Через Swagger UI (Рекомендуется)

1. **Запустите приложение:**
   ```bash
   # Локально
   cd backend && python run.py
   
   # Или через Docker
   docker-compose up -d
   ```

2. **Откройте Swagger UI:**
   - http://localhost:8000/docs

3. **Зарегистрируйтесь:**
   - Endpoint: `POST /api/auth/register`
   - Body: `{"email": "test@example.com", "password": "password123"}`

4. **Войдите:**
   - Endpoint: `POST /api/auth/login`
   - Form data: `username=test@example.com&password=password123`
   - Скопируйте `access_token`

5. **Авторизуйтесь:**
   - Нажмите "Authorize" в Swagger UI
   - Вставьте токен: `Bearer <ваш_токен>`

6. **Подключите WB аккаунт:**
   - Endpoint: `POST /api/wb/accounts`
   - Body: `{"api_key": "ваш_wb_api_токен"}`

7. **Синхронизируйте данные:**
   - Endpoint: `POST /api/wb/sync`
   - Body: `{"date_from": "2024-12-01", "date_to": "2024-12-23"}`

### Вариант 2: Через скрипт

```bash
# Установите токен WB
export WB_TOKEN="ваш_wb_api_токен"

# Запустите скрипт
./scripts/test_wb_api.sh
```

### Вариант 3: Через Python скрипт

```bash
cd backend
python test_wb_connection.py "ваш_wb_api_токен"
```

## Проверка работоспособности

### Тест 1: Проверка API

```bash
curl http://localhost:8000/health
# Должен вернуть: {"status":"healthy"}
```

### Тест 2: Проверка подключения WB

```bash
# Получите токен (см. выше)
TOKEN="ваш_jwt_токен"

# Проверьте аккаунты
curl -X GET http://localhost:8000/api/wb/accounts \
  -H "Authorization: Bearer $TOKEN"
```

### Тест 3: Проверка данных

```bash
# Получение продаж
curl -X GET "http://localhost:8000/api/wb/sales?date_from=2024-12-01&date_to=2024-12-23" \
  -H "Authorization: Bearer $TOKEN"
```

## Типичные проблемы

### Ошибка: "Неверный API токен"

**Решение:**
1. Проверьте правильность токена
2. Убедитесь, что токен не истек
3. Создайте новый токен в личном кабинете WB

### Ошибка: "Rate limit exceeded"

**Решение:**
1. Подождите несколько минут
2. Уменьшите период синхронизации
3. Используйте пагинацию

### Ошибка: "Connection timeout"

**Решение:**
1. Проверьте интернет-соединение
2. Проверьте доступность WB API
3. Увеличьте timeout в настройках

Подробнее: [TESTING_WB.md](TESTING_WB.md)

