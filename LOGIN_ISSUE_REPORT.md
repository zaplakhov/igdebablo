# Отчёт о проблеме с логином (РЕШЕНО)

## Описание проблемы

Не удаётся выполнить вход на http://localhost:9002/ с учётными данными:
- Email: andrey-nch@yandex.ru
- Пароль: test12345

## Решение ✅

Проблема была решена. База данных была переименована из `idebablo` в `igdebablo_db`.

### Текущие настройки

```env
# PostgreSQL
POSTGRES_USER=deniszaplakhov
POSTGRES_DB=igdebablo_db
```

### Данные для входа

- Email: andrey-nch@yandex.ru
- Password: test12345

### Статус системы

- ✅ Frontend запущен (порт 9002)
- ✅ Backend запущен (порт 8000)
- ✅ PostgreSQL запущен
- ✅ База данных igdebablo_db существует
- ✅ Пользователь andrey-nch@yandex.ru существует в базе
- ✅ Все тесты пройдены

### Запуск тестов

```bash
python testpy/run_all_tests.py
```

### Проверка работоспособности

```bash
# Проверка backend
curl http://localhost:8000/health

# Проверка базы данных
psql -U deniszaplakhov -d igdebablo_db -c "SELECT email FROM users WHERE email = 'andrey-nch@yandex.ru';"

# Проверка логина через API
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=andrey-nch@yandex.ru&password=test12345"
```
