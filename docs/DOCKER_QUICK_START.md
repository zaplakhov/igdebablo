# Быстрый старт с Docker

## Запуск за 3 шага

### 1. Подготовка

```bash
# Скопируйте файл с переменными окружения
cp .env.docker.example .env

# Отредактируйте .env и укажите ваш WB API токен (если есть)
# nano .env
```

### 2. Запуск

```bash
# Запуск всех сервисов
docker-compose up -d

# Просмотр логов
docker-compose logs -f
```

### 3. Проверка

- **Backend API:** http://localhost:8000
- **API Docs:** http://localhost:8000/docs
- **Frontend:** http://localhost:9002 (запускайте локально: `npm run dev`)

## Тестирование с реальным WB токеном

### Шаг 1: Получите токен WB

1. Войдите в https://seller.wildberries.ru/
2. Настройки → Интеграции по API → Создать токен
3. Скопируйте токен

### Шаг 2: Подключите аккаунт

1. Откройте http://localhost:8000/docs
2. Зарегистрируйтесь: `POST /api/auth/register`
3. Войдите: `POST /api/auth/login` (скопируйте токен)
4. Нажмите "Authorize" и вставьте токен
5. Подключите WB: `POST /api/wb/accounts` с вашим WB токеном

### Шаг 3: Синхронизируйте данные

```bash
# Через Swagger UI или cURL
POST /api/wb/sync
{
  "date_from": "2024-12-01",
  "date_to": "2024-12-23"
}
```

## Остановка

```bash
docker-compose down
```

## Полезные команды

```bash
# Перезапуск
docker-compose restart

# Просмотр логов backend
docker-compose logs -f backend

# Вход в контейнер
docker-compose exec backend bash

# Применение миграций вручную
docker-compose exec backend alembic upgrade head
```

Подробнее: [DOCKER.md](DOCKER.md)

