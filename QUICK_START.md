# 🚀 Быстрый запуск и остановка проекта

## 📦 Автоматический запуск всех сервисов

### Запуск всего проекта одной командой

```bash
./start_all.sh
```

Этот скрипт автоматически:
1. ✅ Проверяет здоровье сервисов
2. ✅ Запускает PostgreSQL (если не запущен)
3. ✅ Запускает Redis (если не запущен)
4. ✅ Запускает Backend API (порт 8000)
5. ✅ Запускает Celery Worker
6. ✅ Проверяет Frontend (предлагает запустить вручную)
7. ✅ Выполняет финальную проверку здоровья

### Остановка всего проекта

```bash
./stop_all.sh
```

Этот скрипт останавливает:
- Backend API
- Celery Worker
- Celery Beat
- PostgreSQL (по желанию)
- Redis (по желанию)

---

## 🔍 Проверка здоровья сервисов

### Базовая проверка

```bash
python testpy/health_check.py
```

### Проверка только критически важных сервисов

```bash
python testpy/health_check.py --critical-only
```

### Детальный режим с логами

```bash
python testpy/health_check.py --verbose
```

### Вывод в JSON формате

```bash
python testpy/health_check.py --json > health_status.json
```

### Отключить цветной вывод

```bash
python testpy/health_check.py --no-color
```

---

## 📊 Ручной запуск сервисов

Если вы хотите запустить сервисы отдельно:

### Backend API

```bash
./start_backend.sh
```

Или:

```bash
cd backend
source venv/bin/activate
python run.py
```

Backend будет доступен на http://localhost:8000

### Celery Worker

```bash
cd backend
source venv/bin/activate
celery -A app.celery_app worker --loglevel=info
```

### Frontend

```bash
npm run dev
```

Frontend будет доступен на http://localhost:9002

---

## 📝 Рекомендуемый рабочий процесс

### Начало работы

```bash
# 1. Проверка здоровья
./check_health.sh

# 2. Запуск всех сервисов (если не запущены)
./start_all.sh

# 3. Запуск Frontend (в отдельном терминале)
npm run dev
```

### Перед разработкой

```bash
# Проверка здоровья
python testpy/health_check.py --critical-only

# Если всё ок - начинайте разработку
```

### Перед коммитом

```bash
# Проверка здоровья
python testpy/health_check.py

# Запуск тестов
python testpy/run_all_tests.py

# Если всё ок - коммит
git add .
git commit -m "..."
```

### Конец работы

```bash
# Остановка всех сервисов
./stop_all.sh
```

---

## 🎯 Проверки

### Критически важные сервисы

- ✅ PostgreSQL (5432) - база данных
- ✅ Redis (6379) - брокер сообщений для Celery
- ✅ Backend API (8000) - API сервер
- ✅ Celery Worker - обработчик асинхронных задач

### Дополнительные сервисы

- ⚠️  Frontend (9002) - веб-интерфейс
- ⚠️  Celery Beat - планировщик задач

---

## 📚 Логи

### Backend

```bash
# Просмотр логов
tail -f /tmp/backend.log

# Или просмотр в реальном времени
tail -f backend/logs/app.log
```

### Celery

```bash
# Просмотр логов
tail -f /tmp/celery.log
```

### PostgreSQL

```bash
# Статус
brew services list | grep postgres

# Логи
tail -f /usr/local/var/log/postgresql.log
```

### Redis

```bash
# Статус
redis-cli ping

# Мониторинг
redis-cli monitor
```

---

## ⚠️ Решение проблем

### PostgreSQL не запускается

```bash
brew services restart postgresql
```

### Redis не запускается

```bash
brew services restart redis
```

### Backend не запускается

```bash
# Проверьте порт 8000
lsof -i :8000

# Остановите процесс если занят
kill -9 <PID>
```

### Celery Worker не запускается

```bash
# Проверьте что Redis работает
redis-cli ping

# Проверьте что Backend работает
curl http://localhost:8000/health
```

---

## 🔗 Полезные ссылки

- API Документация: http://localhost:8000/docs
- Health Check: http://localhost:8000/health
- Frontend: http://localhost:9002
- Полная документация: [docs/SETUP.md](docs/SETUP.md)
