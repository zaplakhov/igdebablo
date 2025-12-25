# И где бабло? Backend

Python FastAPI бэкенд для приложения И где бабло?.

## Установка

1. Создайте виртуальное окружение:
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows
```

2. Установите зависимости:
```bash
pip install -r requirements.txt
```

3. Создайте файл `.env` на основе `.env.example`:
```bash
cp .env.example .env
```

4. Настройте переменные окружения в `.env`:
- `DATABASE_URL` - строка подключения к PostgreSQL
- `JWT_SECRET` - секретный ключ для JWT
- И другие настройки

5. Создайте базу данных PostgreSQL:
```bash
createdb igdebablo
```

6. Примените миграции:
```bash
alembic upgrade head
```

## Запуск

### Режим разработки:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Production:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## Миграции базы данных

### Создать новую миграцию:
```bash
alembic revision --autogenerate -m "описание изменений"
```

### Применить миграции:
```bash
alembic upgrade head
```

### Откатить миграцию:
```bash
alembic downgrade -1
```

## Структура проекта

```
backend/
├── app/
│   ├── api/           # API роуты
│   ├── models/         # SQLAlchemy модели
│   ├── schemas/        # Pydantic схемы
│   ├── services/       # Бизнес-логика
│   ├── telegram/       # Telegram бот
│   ├── utils/          # Утилиты
│   ├── middleware/     # Middleware
│   ├── config.py       # Конфигурация
│   ├── database.py     # Настройка БД
│   └── main.py         # Точка входа
├── alembic/            # Миграции БД
├── requirements.txt    # Зависимости
└── .env.example        # Пример переменных окружения
```

## API документация

После запуска приложения документация доступна по адресам:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

