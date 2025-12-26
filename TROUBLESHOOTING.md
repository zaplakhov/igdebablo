 # Решение проблем

 > **Совет:** Для подробной инструкции по запуску и проверке всех сервисов см. [SETUP.md](SETUP.md)

 ## Содержание

1. [Ошибка "Failed to fetch" при входе](#ошибка-failed-to-fetch-при-входе)
2. [Redis и Celery проблемы](#redis-и-celery-проблемы)
3. [Синхронизация данных Wildberries не работает](#синхронизация-данных-wildberries-не-работает)
4. [Другие ошибки](#другие-ошибки)

 ---

 ## Ошибка "Failed to fetch" при входе

### Причина
Фронтенд не может подключиться к бэкенду API.

### Решение

1. **Проверьте, что бэкенд запущен:**
   ```bash
   docker-compose ps
   curl http://localhost:8000/health
   ```
   Должен вернуть: `{"status":"healthy"}`

2. **Создайте файл `.env.local` в корне проекта:**
   ```bash
   echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
   ```

3. **Перезапустите фронтенд:**
   ```bash
   # Остановите (Ctrl+C) и запустите снова
   npm run dev
   ```

4. **Проверьте в браузере:**
   - Откройте консоль разработчика (F12)
   - Перейдите на вкладку Network
   - Попробуйте войти снова
   - Посмотрите, какой URL используется для запроса
   - Проверьте, есть ли ошибки CORS

5. **Проверьте CORS настройки:**
   - Бэкенд должен разрешать запросы с `http://localhost:9002`
   - Проверьте `backend/app/config.py` - `CORS_ORIGINS`

### Частые проблемы

**Проблема:** Бэкенд не запускается
```bash
# Проверьте логи
docker-compose logs backend

# Перезапустите
docker-compose restart backend
```

**Проблема:** CORS ошибки
- Убедитесь, что `CORS_ORIGINS` в `.env` содержит `http://localhost:9002`
- Перезапустите бэкенд после изменения `.env`

 **Проблема:** Фронтенд использует неправильный URL
 - Проверьте `.env.local` - должен быть `NEXT_PUBLIC_API_URL=http://localhost:8000`
 - Перезапустите фронтенд после создания/изменения `.env.local`

 ---

 ## Redis и Celery проблемы

 ### Celery worker не выполняет задачи

 **Симптомы:**
 - Задачи синхронизации Wildberries не выполняются
 - Статус задачи остается "pending" или "running" без прогресса
 - Фронтенд показывает "Загрузка данных..." без изменения прогресса

 **Решение:**

 1. **Проверьте, что Redis запущен:**
    ```bash
    # Docker
    docker-compose ps redis

    # Локально
    redis-cli ping
    # Должен вернуть: PONG
    ```

 2. **Если Redis не установлен (локально):**
    ```bash
    # macOS
    brew install redis
    brew services start redis

    # Linux
    sudo apt-get install redis-server
    sudo systemctl start redis
    ```

 3. **Проверьте статус Celery worker:**
    ```bash
    # Docker
    docker-compose ps celery_worker

    # Локально
    ps aux | grep celery | grep -v grep
    ```

 4. **Если Celery worker не запущен (локально):**
    ```bash
    cd backend
    celery -A app.celery_app worker --loglevel=info --logfile=/tmp/celery_worker.log
    ```

 5. **Проверьте логи Celery:**
    ```bash
    # Docker
    docker-compose logs -f celery_worker

    # Локально
    tail -f /tmp/celery_worker.log
    ```

 6. **Перезапустите Celery worker:**
    ```bash
    # Docker
    docker-compose restart celery_worker

    # Локально
    ps aux | grep celery | grep -v grep | awk '{print $2}' | xargs kill -9
    cd backend
    celery -A app.celery_app worker --loglevel=info
    ```

 ### Redis не запускается

 **Решение:**

 ```bash
 # Проверьте порт
 lsof -i :6379

 # Если порт занят, остановите процесс или измените порт в конфиге Redis

 # Перезапустите Redis
 brew services restart redis  # macOS
 # или
 sudo systemctl restart redis  # Linux
 ```

 ---

 ## Синхронизация данных Wildberries не работает

 **Симптомы:**
 - Аккаунт Wildberries подключен, но данные не загружаются
 - Прогресс синхронизации не меняется
 - В фронтенде показывается "Загрузка данных..." но нет прогресса

 **Решение:**

 1. **Проверьте статус задачи синхронизации:**
    ```bash
    docker-compose exec backend python -c "
    from app.database import get_db
    from app.models.sync_task import SyncTask
    db = next(get_db())
    task = db.query(SyncTask).order_by(SyncTask.created_at.desc()).first()
    if task:
        print(f'Статус: {task.status}')
        print(f'Прогресс: {task.progress}%')
        print(f'Загружено: {task.records_imported}')
        print(f'Сообщение: {task.message}')
        print(f'Ошибка: {task.error_message}')
    "
    ```

 2. **Если статус "failed", проверьте ошибку в логах:**
    ```bash
    docker-compose logs celery_worker | grep -i error | tail -20
    ```

 3. **Если статус "running" но нет прогресса > 1 минуты:**
    - Celery worker не выполняет задачу
    - Перезапустите задачу:
    ```bash
    docker-compose exec backend python -c "
    from app.database import get_db
    from app.models.sync_task import SyncTask
    from app.tasks.wb_history_sync import sync_wb_full_history
    db = next(get_db())
    task = db.query(SyncTask).order_by(SyncTask.created_at.desc()).first()
    if task and task.status == 'running':
        task.status = 'pending'
        task.progress = 0
        db.commit()
        sync_wb_full_history.delay(task.id, task.wb_account_id)
        print(f'Задача {task.id} перезапущена')
    "
    ```

 4. **Проверьте подключение к WB API:**
    ```bash
    docker-compose exec backend python -c "
    from app.database import get_db
    from app.models.wb_account import WBAccount
    from app.utils.encryption import decrypt_token
    db = next(get_db())
    account = db.query(WBAccount).first()
    if account:
        import httpx
        token = decrypt_token(account.api_key)
        response = httpx.get('https://statistics-api.wildberries.ru/api/v5/supplier/reportDetailByPeriod',
                           params={'dateFrom': '2024-01-01', 'dateTo': '2024-01-02', 'limit': 1},
                           headers={'Authorization': token})
        print(f'Status: {response.status_code}')
    "
    ```

 ---

 ## Другие ошибки

## Другие ошибки

### "ModuleNotFoundError" при запуске скриптов
Используйте Docker:
```bash
docker-compose exec backend python scripts/create_admin_simple.py
```

### База данных не подключается
```bash
# Проверьте статус PostgreSQL
docker-compose ps postgres

# Проверьте логи
docker-compose logs postgres

# Перезапустите
docker-compose restart postgres
```

