# Руководство по разработке И где бабло?

## Структура проекта

```
igdebablo/
├── frontend/              # Next.js фронтенд
│   └── src/
│       ├── app/          # Страницы и роуты
│       ├── components/   # React компоненты
│       └── lib/          # Утилиты и API клиент
│
├── backend/              # Python FastAPI бэкенд
│   └── app/
│       ├── api/          # API роуты
│       ├── models/       # SQLAlchemy модели
│       ├── schemas/      # Pydantic схемы
│       ├── services/     # Бизнес-логика
│       ├── utils/        # Утилиты
│       └── telegram/     # Telegram бот
│
└── docs/                 # Документация
```

## Запуск проекта

### Backend

1. Перейдите в директорию backend:
```bash
cd backend
```

2. Активируйте виртуальное окружение:
```bash
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows
```

3. Установите зависимости (если еще не установлены):
```bash
pip install -r requirements.txt
```

4. Настройте переменные окружения:
```bash
cp .env.example .env
# Отредактируйте .env файл
```

5. Примените миграции БД:
```bash
alembic upgrade head
```

6. Запустите сервер:
```bash
python run.py
```

Сервер будет доступен по адресу: http://localhost:8000

### Frontend

1. Перейдите в корневую директорию проекта:
```bash
cd ..
```

2. Установите зависимости (если еще не установлены):
```bash
npm install
```

3. Запустите dev сервер:
```bash
npm run dev
```

Фронтенд будет доступен по адресу: http://localhost:9002

## Разработка

### Добавление нового API endpoint

1. Создайте Pydantic схему в `app/schemas/`
2. Добавьте бизнес-логику в `app/services/`
3. Создайте роут в `app/api/`
4. Подключите роут в `app/main.py`
5. Обновите документацию в `docs/api.md`

### Работа с базой данных

#### Создание миграции

```bash
alembic revision --autogenerate -m "описание изменений"
```

#### Применение миграций

```bash
alembic upgrade head
```

#### Откат миграции

```bash
alembic downgrade -1
```

### Тестирование API

1. Запустите backend сервер
2. Откройте Swagger UI: http://localhost:8000/docs
3. Используйте интерактивную документацию для тестирования endpoints

### Переменные окружения

Основные переменные окружения (см. `.env.example`):

- `DATABASE_URL` - строка подключения к PostgreSQL
- `JWT_SECRET` - секретный ключ для JWT токенов
- `TELEGRAM_BOT_TOKEN` - токен Telegram бота
- `WB_API_BASE_URL` - базовый URL Wildberries API

## Архитектура

### Backend

- **FastAPI** - веб-фреймворк
- **SQLAlchemy** - ORM для работы с БД
- **Alembic** - миграции БД
- **Pydantic** - валидация данных
- **JWT** - аутентификация

### Frontend

- **Next.js 15** - React фреймворк
- **TypeScript** - типизация
- **Tailwind CSS** - стилизация
- **shadcn/ui** - UI компоненты

## Полезные команды

### Backend

```bash
# Запуск сервера
python run.py

# Проверка типов
mypy app/

# Форматирование кода
black app/

# Линтинг
flake8 app/
```

### Frontend

```bash
# Запуск dev сервера
npm run dev

# Сборка для production
npm run build

# Проверка типов
npm run typecheck

# Линтинг
npm run lint
```

## Документация

- [API Документация](api.md) - описание всех API endpoints
- [План разработки](plan.md) - детальный план MVP
- [Техническое описание](blueprint.md) - общее описание проекта

