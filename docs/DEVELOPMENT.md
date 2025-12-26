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

### Классификация операций Wildberries

Система автоматически классифицирует все операции от Wildberries API в 19 типов:

**Функция классификации:** `app/utils/wb_parser.py` - `classify_operation()`

**Основные типы операций:**
- `sale` (Продажа) - ~17.9%
- `reimbursement` (Возмещение издержек) - ~43.9%
- `logistics_delivery` (Логистика) - ~23.1%
- `pvz_reimbursement` (Возмещение за ПВЗ) - ~11.2%
- `return` (Возврат) - ~0.4%
- `storage` (Хранение) - ~0.9%
- `penalty` (Штрафы) - ~0.1%
- Прочие корректировки и удержания

**Добавление нового типа операции:**
1. Определите `payment_reason` в ответе WB API
2. Добавьте условие в функцию `classify_operation()` в `app/utils/wb_parser.py`
3. Пересинхронизируйте данные для обновления классификации

**Пересинхронизация данных:**
```bash
# Через API (админ)
curl -X POST "http://localhost:8000/api/wb/resync-period?date_from=2024-01-29&date_to=2025-12-25" \
  -H "Authorization: Bearer <admin_token>"

# Прямое удаление и перезагрузка
docker-compose exec backend python -c "
from app.database import get_db
from app.models.sales_data import SalesData
db = next(get_db())
db.query(SalesData).delete()
db.commit()
"

docker-compose exec backend python -c "
from app.database import get_db
from app.models.wb_account import WBAccount
db = next(get_db())
db.query(WBAccount).update({'is_fully_synced': False, 'last_sync_at': None})
db.commit()
"
```

**Проверка классификации:**
```bash
docker-compose exec backend python -c "
from app.database import get_db
from app.models.sales_data import SalesData
from sqlalchemy import text
db = next(get_db())
result = db.execute(text('''
    SELECT operation_type, COUNT(*) as cnt 
    FROM sales_data 
    GROUP BY operation_type 
    ORDER BY cnt DESC
'''))
for row in result:
    print(f'{row[0]:35s}: {row[1]:6d}')
"
```

**Документация:** Подробнее см. [WB_CLASSIFICATION.md](WB_CLASSIFICATION.md)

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
- [Классификация операций WB](WB_CLASSIFICATION.md) - типы операций Wildberries

