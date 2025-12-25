# Решение проблем

> **Совет:** Для подробной инструкции по запуску и проверке всех сервисов см. [SETUP.md](SETUP.md)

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

