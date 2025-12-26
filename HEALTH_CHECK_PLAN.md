# 📋 План развития системы проверки здоровья приложения

## 🎯 Цель

Создать автоматизированную систему для проверки всех критически важных компонентов приложения перед разработкой и при каждом коммите, чтобы сделать процесс разработки более стабильным и предсказуемым.

## 📊 Варианты реализации

### Вариант 1: Быстрая проверка командой ⚡
**Статус:** ✅ РЕАЛИЗОВАНО

**Команда одной строкой для проверки всех сервисов:**
```bash
python testpy/health_check.py
```

**Результат:**
```
🏥 ПРОВЕРКА ЗДОРОВЬЯ ПРИЛОЖЕНИЯ
=====================================
✅ PostgreSQL (5432) - работает
✅ Redis (6379) - работает
✅ Backend (8000) - работает
✅ Frontend (9002) - работает
✅ Celery Worker - активен
⚠️  Celery Beat - не запущен
=====================================
Статус: 5/6 сервисов работают (83%)
```

**Функционал:**
- ✅ Проверка портов (lsof/netstat)
- ✅ Проверка процессов (ps aux)
- ✅ API health checks (HTTP запросы)
- ✅ Проверка БД (попытка подключения)
- ✅ Проверка Redis (redis-cli ping)
- ✅ Проверка Celery (celery inspect ping)
- ✅ Цветной вывод (зелёный/жёлтый/красный)
- ✅ Код возврата (0 = всё ок, 1 = проблемы)

---

### Вариант 2: Pre-commit Hook 🛡️
**Статус:** ❌ НЕ РЕАЛИЗОВАНО

**Автоматическая проверка перед каждым коммитом:**

```bash
# Установка
./scripts/setup_git_hooks.sh
```

**При каждом коммите автоматически:**
1. Запускается `health_check.py`
2. Запускаются тесты `testpy/run_all_tests.py`
3. Проверяется TypeScript (`npm run typecheck`)
4. Проверяется linting (`npm run lint`)
5. Если что-то не проходит - коммит отменяется

**Файл:** `.git/hooks/pre-commit`

---

### Вариант 3: GitHub Actions CI/CD 🚀
**Статус:** ❌ НЕ РЕАЛИЗОВАНО

**Автоматическая проверка при каждом push:**

**Файл:** `.github/workflows/health-check.yml`

**Проверки:**
- Запуск Backend в Docker
- Запуск Frontend
- Health check всех сервисов
- Запуск всех тестов
- Проверка TypeScript
- Проверка linting

---

### Вариант 4: Интерактивный Dashboard 📊
**Статус:** ❌ НЕ РЕАЛИЗОВАНО

**Web-страница с реальным статусом всех сервисов:**

**Файлы:**
- `scripts/health_dashboard.py` - Flask сервер
- `scripts/templates/dashboard.html` - HTML шаблон

**Запуск:**
```bash
python scripts/health_dashboard.py
# Откройте: http://localhost:9003
```

---

### Вариант 5: Автоматический перезапуск ♻️ (Watchdog)
**Статус:** ❌ НЕ РЕАЛИЗОВАНО

**Скрипт для автоматического перезапуска упавших сервисов:**

**Файл:** `scripts/watchdog.sh`

**Функции:**
- Проверка PostgreSQL каждые 10 сек
- Проверка Redis каждые 10 сек
- Проверка Backend каждые 10 сек
- Проверка Celery Worker каждые 10 сек
- Автоматический перезапуск при обнаружении проблем

---

## 📦 Структура создаваемых файлов

```
igdebablo/
├── testpy/
│   ├── health_check.py          # ✅ Вариант 1 - Основной скрипт проверки
│   ├── test_login.py           # ✅ Уже есть
│   ├── test_database.py        # ✅ Уже есть
│   └── run_all_tests.py       # ✅ Уже есть
│
├── scripts/
│   ├── setup_git_hooks.sh     # ❌ Вариант 2 - Установка pre-commit hooks
│   ├── health_dashboard.py    # ❌ Вариант 4 - Web dashboard
│   ├── templates/
│   │   └── dashboard.html    # ❌ HTML для dashboard
│   └── watchdog.sh           # ❌ Вариант 5 - Автоматический перезапуск
│
├── .github/
│   └── workflows/
│       └── health-check.yml   # ❌ Вариант 3 - GitHub Actions CI/CD
│
└── HEALTH_CHECK_PLAN.md        # ✅ Этот файл - План развития
```

---

## 🎯 План реализации

### ✅ Этап 1: Базовая проверка (Выполнено)
- [x] Создать `testpy/health_check.py`
- [x] Добавить команду в `AGENTS.md`
- [x] Протестировать локально
- [x] Документировать в `testpy/README.md`

### ❌ Этап 2: Pre-commit hook
- [ ] Создать `scripts/setup_git_hooks.sh`
- [ ] Создать `.git/hooks/pre-commit`
- [ ] Протестировать
- [ ] Документировать

### ❌ Этап 3: GitHub Actions
- [ ] Создать `.github/workflows/health-check.yml`
- [ ] Протестировать локально с `act`
- [ ] Push в GitHub
- [ ] Проверить работает ли в Actions

### ❌ Этап 4: Опциональные улучшения
- [ ] Создать health dashboard (Вариант 4)
- [ ] Создать watchdog скрипт (Вариант 5)
- [ ] Добавить уведомления в Telegram

---

## 📋 Критически важные компоненты

| Компонент | Порт | Статус проверки | Приоритет |
|-----------|------|-----------------|-----------|
| PostgreSQL (локальный) | 5432 | ✅ health_check.py | КРИТИЧНЫЙ |
| Redis | 6379 | ✅ health_check.py | КРИТИЧНЫЙ |
| Backend FastAPI | 8000 | ✅ health_check.py | КРИТИЧНЫЙ |
| Frontend Next.js | 9002 | ✅ health_check.py | ВЫСОКИЙ |
| Celery Worker | - | ✅ health_check.py | КРИТИЧНЫЙ |
| Celery Beat (scheduler) | - | ✅ health_check.py | СРЕДНИЙ |

---

## 📚 Документация

### Использование Варианта 1 (реализовано)

```bash
# Запуск проверки всех сервисов
python testpy/health_check.py

# Детальный режим с логами
python testpy/health_check.py --verbose

# Проверка только критически важных сервисов
python testpy/health_check.py --critical-only

# Вывод в JSON формате
python testpy/health_check.py --json
```

### Интеграция в разработку

**Перед началом работы:**
```bash
# 1. Проверка всех сервисов
python testpy/health_check.py

# 2. Если всё ок - запуск фронтенда
npm run dev

# 3. В другом терминале запуск backend
./start_backend.sh

# 4. Проверка Celery worker
celery -A app.celery_app worker --loglevel=info
```

**Перед коммитом:**
```bash
# 1. Проверка сервисов
python testpy/health_check.py

# 2. Запуск тестов
python testpy/run_all_tests.py

# 3. Проверка типов
npm run typecheck

# 4. Проверка linting
npm run lint

# 5. Если всё ок - коммит
git add .
git commit -m "Описание изменений"
```

---

## 🔧 Технические детали

### Проверка PostgreSQL
```python
import psycopg2

try:
    conn = psycopg2.connect(DATABASE_URL)
    conn.close()
    return True
except:
    return False
```

### Проверка Redis
```python
import redis

try:
    r = redis.Redis(host='localhost', port=6379)
    r.ping()
    return True
except:
    return False
```

### Проверка Backend
```python
import requests

try:
    response = requests.get('http://localhost:8000/health', timeout=5)
    return response.status_code == 200
except:
    return False
```

### Проверка Celery Worker
```python
import subprocess

result = subprocess.run(
    ['celery', '-A', 'app.celery_app', 'inspect', 'ping'],
    capture_output=True,
    timeout=5
)
return result.returncode == 0
```

---

## 📊 Метрики и отчётность

### Коды возврата
- `0` - Все сервисы работают ✅
- `1` - Один или несколько сервисов не работают ❌

### Примеры использования в скриптах

```bash
#!/bin/bash

# Проверка перед запуском разработки
python testpy/health_check.py
if [ $? -ne 0 ]; then
    echo "❌ Нельзя начать разработку - сервисы не работают"
    exit 1
fi

echo "✅ Всё готово для разработки"
```

```bash
#!/bin/bash

# Проверка перед деплоем
python testpy/health_check.py
if [ $? -ne 0 ]; then
    echo "❌ Нельзя деплоить - сервисы не работают"
    exit 1
fi

python testpy/run_all_tests.py
if [ $? -ne 0 ]; then
    echo "❌ Нельзя деплоить - тесты не проходят"
    exit 1
fi

echo "✅ Всё готово для деплоя"
```

---

## 🎓 Обучение команды

### Рекомендуемый рабочий процесс

1. **Начало работы дня:**
   ```bash
   # Открыть терминал 1
   python testpy/health_check.py
   
   # Открыть терминал 2 (если backend не запущен)
   ./start_backend.sh
   
   # Открыть терминал 3 (если Celery не запущен)
   cd backend && celery -A app.celery_app worker --loglevel=info
   
   # Открыть терминал 4 (фронтенд)
   npm run dev
   ```

2. **При внесении изменений:**
   ```bash
   # 1. Сделать изменения
   # 2. Проверить работоспособность
   python testpy/health_check.py
   
   # 3. Запустить тесты
   python testpy/run_all_tests.py
   ```

3. **Перед коммитом:**
   ```bash
   # 1. Проверить типы
   npm run typecheck
   
   # 2. Проверить линтер
   npm run lint
   
   # 3. Проверить сервисы
   python testpy/health_check.py
   
   # 4. Коммит
   git add .
   git commit -m "..."
   ```

---

## 🚀 Планы на будущее

### Приоритетные улучшения:
1. ⏳ Реализовать Pre-commit hook (Этап 2)
2. ⏳ Добавить GitHub Actions (Этап 3)
3. ⏳ Создать health dashboard (Этап 4)
4. ⏳ Добавить watchdog для продакшена (Этап 5)
5. ⏳ Интеграция с уведомлениями в Telegram
6. ⏳ Добавление Grafana/Prometheus для мониторинга
7. ⏳ Alert Manager для оповещений

### Опциональные улучшения:
- ⏳ Добавить проверку Telegram бота
- ⏳ Добавить проверку доступности WB API
- ⏳ Добавить проверку размера БД
- ⏳ Добавить проверку свободного места на диске
- ⏳ Добавить проверку нагрузки CPU/RAM
- ⏳ Добавить историю статусов сервисов
- ⏳ Добавить график доступности сервисов

---

## 📞 Поддержка

Если возникли проблемы:
1. Проверьте документацию в `testpy/README.md`
2. Проверьте документацию в `docs/SETUP.md`
3. Посмотрите логи в `/tmp/backend.log` и `/tmp/celery.log`
4. Запустите детальный режим: `python testpy/health_check.py --verbose`

---

**Дата создания:** 26 декабря 2025  
**Последнее обновление:** 26 декабря 2025  
**Статус:** Вариант 1 реализован, остальные в планах
