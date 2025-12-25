# Создание администратора

В системе И где бабло? нет предустановленного администратора. Первого администратора нужно создать вручную.

## Способ 1: Через Docker (рекомендуется, если используете Docker)

```bash
# Убедитесь, что контейнеры запущены
docker-compose up -d

# Запустите скрипт
docker-compose exec backend python scripts/create_admin_simple.py
```

Или используйте готовый скрипт:
```bash
./backend/scripts/create_admin_docker.sh
```

Создаст администратора с данными:
- **Email:** `admin@igdebablo.com`
- **Password:** `admin123`

⚠️ **ВАЖНО:** Измените пароль после первого входа!

## Способ 2: С виртуальным окружением

```bash
cd backend

# Активируйте виртуальное окружение
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows

# Запустите скрипт
python scripts/create_admin_simple.py
```

## Способ 3: Интерактивный скрипт

```bash
cd backend
source venv/bin/activate  # или через Docker: docker-compose exec backend bash
python scripts/create_admin.py
```

Скрипт запросит:
- Email администратора
- Пароль (дважды для подтверждения)

Если пользователь с таким email уже существует, скрипт предложит сделать его администратором.

## Способ 3: Через базу данных (PostgreSQL)

```sql
-- Подключитесь к БД
psql -d igdebablo

-- Создайте хеш пароля через Python
python -c "from app.utils.auth import get_password_hash; print(get_password_hash('ваш_пароль'))"

-- Вставьте пользователя
INSERT INTO users (email, password_hash, is_active, is_admin)
VALUES ('admin@example.com', 'полученный_хеш', true, true);
```

## Способ 4: Через API (если уже есть пользователь)

1. Войдите как обычный пользователь
2. Откройте Swagger UI: http://localhost:8000/docs
3. Найдите endpoint `PATCH /api/users/{user_id}/block` (или используйте SQL)

Или через SQL:
```sql
UPDATE users SET is_admin = true WHERE email = 'ваш_email@example.com';
```

## Проверка

После создания администратора:

1. Войдите в систему с созданными учетными данными
2. Перейдите на страницу `/admin`
3. Вы должны увидеть панель администратора

## Безопасность

- ⚠️ Никогда не используйте дефолтные пароли в production
- ✅ Используйте сложные пароли (минимум 12 символов)
- ✅ Регулярно меняйте пароли администраторов
- ✅ Ограничьте количество администраторов

## Список администраторов

Проверить список всех администраторов:

```sql
SELECT id, email, is_admin, is_active, created_at 
FROM users 
WHERE is_admin = true;
```

