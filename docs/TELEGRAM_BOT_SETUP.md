# Настройка Telegram бота для привязки аккаунтов

## Быстрая настройка

### 1. Создание бота

1. Откройте Telegram и найдите [@BotFather](https://t.me/BotFather)
2. Отправьте команду `/newbot`
3. Следуйте инструкциям и укажите имя и username бота
4. Сохраните полученный токен

### 2. Настройка токена

Добавьте токен в `.env` файл:

```env
TELEGRAM_BOT_TOKEN=ваш_токен_от_botfather
TELEGRAM_BOT_USERNAME=имя_вашего_бота  # без @
```

### 3. Запуск бота (опционально)

Если хотите запустить бота как отдельный процесс:

**Локально:**
```bash
cd backend
python run_telegram_bot.py
```

**Через Docker:**
```bash
docker-compose exec backend python run_telegram_bot.py
```

**Или добавьте в `docker-compose.yml` отдельный сервис для бота:**
```yaml
telegram-bot:
  build:
    context: ./backend
    dockerfile: Dockerfile
  container_name: igdebablo-telegram-bot
  environment:
    DATABASE_URL: postgresql://${POSTGRES_USER:-postgres}:${POSTGRES_PASSWORD:-postgres}@postgres:5432/${POSTGRES_DB:-igdebablo}
    TELEGRAM_BOT_TOKEN: ${TELEGRAM_BOT_TOKEN:-}
    TELEGRAM_BOT_USERNAME: ${TELEGRAM_BOT_USERNAME:-igdebablo_bot}
  depends_on:
    - postgres
    - backend
  command: python run_telegram_bot.py
  networks:
    - igdebablo-network
```

**Примечание:** Бот должен иметь доступ к той же базе данных, что и основное приложение, чтобы работать с кодами привязки.

## Как это работает

1. Пользователь нажимает "Привязать Telegram" в настройках
2. Генерируется уникальный 6-значный код (действителен 5 минут)
3. Пользователь видит код и ссылку на бота
4. Пользователь открывает Telegram, находит бота и отправляет код
5. Бот автоматически получает `chat_id` из сообщения
6. Бот привязывает `chat_id` к аккаунту пользователя через API
7. Приложение автоматически обновляет статус привязки

## Альтернативный вариант (без отдельного процесса бота)

Если не хотите запускать бот отдельно, можно использовать Telegram Webhook или настроить бота через BotFather для работы через API.

## Проверка работы

1. Убедитесь, что `TELEGRAM_BOT_TOKEN` установлен
2. Запустите бота (если используете отдельный процесс)
3. Откройте настройки в приложении
4. Нажмите "Привязать Telegram"
5. Отправьте код боту
6. Проверьте, что привязка прошла успешно

