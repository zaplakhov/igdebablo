# Поддержка тестовых токенов Wildberries

## Выполненные изменения

### 1. Определение тестовых токенов
Добавлена функция `is_test_token()`, которая проверяет JWT payload токена на наличие поля `"t": true`, что указывает на тестовый токен.

### 2. Использование sandbox URL
Для тестовых токенов используется базовый URL: `https://statistics-api-sandbox.wildberries.ru` вместо `https://api.wildberries.ru`.

### 3. Проверка валидности токена (ping)
Для тестовых токенов:
- Используется endpoint `/api/v1/supplier/reportDetailByPeriod` для проверки валидности
- Если получаем ответ 200 или 404, токен считается валидным
- 404 может означать отсутствие данных, но токен валиден

Для обычных токенов:
- Используется стандартный endpoint `/ping` на `common-api.wildberries.ru`

### 4. Получение данных о продажах
Для тестовых токенов:
- Сразу используется endpoint `reportDetailByPeriod` из sandbox
- Не делается попытка использовать стандартный endpoint `/api/v1/supplier/sales`

Для обычных токенов:
- Сначала пробуется стандартный endpoint
- При 404 используется fallback на `reportDetailByPeriod`

## Тестирование

Тестовый токен для аккаунта `deni-z@yandex.ru`:
```
eyJhbGciOiJFUzI1NiIsImtpZCI6IjIwMjUwOTA0djEiLCJ0eXAiOiJKV1QifQ.eyJhY2MiOjIsImVudCI6MSwiZXhwIjoxNzgyMjgzNzAwLCJpZCI6IjAxOWI0YzhhLTcyNDAtN2NlZC04MjZlLTkyMmUyODg0NGNiZCIsImlpZCI6MjQ3NTY0NjEsIm9pZCI6MzA0Mjg3LCJzIjowLCJzaWQiOiIzYjVlZDc4Ni04OGNhLTRhYzgtYWUyNC1mZWNjMzc1OTlmMDUiLCJ0Ijp0cnVlLCJ1aWQiOjI0NzU2NDYxfQ.-vc5cjCw1ZH758JCecab9ipbdgYN926Fz9_3WIQpZ7q3bh6Y9U-QU4UZiNdEzAqyQ7ByLFHQVb3gk51fYqiM0g
```

## Документация
- Песочница WB API: https://dev.wildberries.ru/sandbox
- Документация по статистике: https://dev.wildberries.ru/ru/openapi/reports




