#!/bin/bash
#
# Скрипт для автоматического запуска всего проекта
# Запускает все компоненты в правильном порядке и проверяет их здоровье
#

set -e  # Прерывание при ошибке

echo "🚀 ЗАПУСК ПРОЕКТА 'И ГДЕ БАБЛО?'"
echo ""

# Цвета
GREEN='\033[92m'
YELLOW='\033[93m'
RED='\033[91m'
NC='\033[0m'

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"

check_http() {
    local url="$1"
    curl -s --max-time 5 "$url" > /dev/null 2>&1
}

wait_for_http() {
    local url="$1"
    local attempts="$2"
    local label="$3"

    echo "Ожидание готовности $label..."
    for i in $(seq 1 "$attempts"); do
        sleep 2
        if check_http "$url"; then
            echo -e "${GREEN}✅ $label готов${NC}"
            return 0
        fi
        echo "  Ожидание... ($i/$attempts)"
    done

    return 1
}

stop_stale_process() {
    local pattern="$1"
    local label="$2"

    if pgrep -f "$pattern" > /dev/null; then
        echo -e "${YELLOW}⚠️  Найден зависший $label, перезапуск...${NC}"
        pkill -f "$pattern" || true
        sleep 2
    fi
}

activate_backend_venv() {
    cd "$BACKEND_DIR"

    if [ -d ".venv" ]; then
        source .venv/bin/activate
    elif [ -d "venv" ]; then
        source venv/bin/activate
    else
        echo "Создание виртуального окружения..."
        python3 -m venv .venv
        source .venv/bin/activate
    fi
}

# Шаг 1: Проверка здоровья
echo "📋 Шаг 1: Проверка здоровья сервисов..."
if ! python backend/tests/integration/health_check.py --critical-only --no-color > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠️  Некоторые критически важные сервисы не работают${NC}"
    echo ""
    echo "Запуск сервисов..."
else
    echo -e "${GREEN}✅ Все сервисы работают${NC}"
    echo ""
    echo "Проект уже запущен!"
    exit 0
fi

# Шаг 2: Проверка PostgreSQL
echo ""
echo "📋 Шаг 2: Проверка PostgreSQL..."
if ! pg_isready -h localhost -U deniszaplakhov > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠️  PostgreSQL не запущен${NC}"
    echo "Запуск PostgreSQL через Homebrew..."
    brew services start postgresql
    sleep 3
fi
if pg_isready -h localhost -U deniszaplakhov > /dev/null 2>&1; then
    echo -e "${GREEN}✅ PostgreSQL работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить PostgreSQL${NC}"
    exit 1
fi

# Шаг 3: Проверка Redis
echo ""
echo "📋 Шаг 3: Проверка Redis..."
if ! redis-cli ping > /dev/null 2>&1; then
    echo -e "${YELLOW}⚠️  Redis не запущен${NC}"
    echo "Запуск Redis через Homebrew..."
    brew services start redis
    sleep 2
fi
if redis-cli ping > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Redis работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить Redis${NC}"
    exit 1
fi

# Шаг 4: Запуск Backend
echo ""
echo "📋 Шаг 4: Запуск Backend..."
if ! check_http "http://localhost:8000/health"; then
    echo "Запуск Backend API..."

    stop_stale_process "python.*run.py" "Backend"
    activate_backend_venv

    pip install -q -r requirements.txt
    echo "Применение миграций Backend..."
    alembic upgrade head

    nohup python run.py > /tmp/backend.log 2>&1 &
    BACKEND_PID=$!
    echo "Backend запущен (PID: $BACKEND_PID)"
    echo "Логи: /tmp/backend.log"

    cd "$PROJECT_ROOT"

    if ! wait_for_http "http://localhost:8000/health" 10 "Backend"; then
        echo -e "${RED}❌ Не удалось дождаться готовности Backend${NC}"
    fi
fi

if check_http "http://localhost:8000/health"; then
    echo -e "${GREEN}✅ Backend работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить Backend${NC}"
    echo "Логи: /tmp/backend.log"
    exit 1
fi

# Шаг 5: Запуск Celery Worker'ов
echo ""
echo "📋 Шаг 5: Запуск Celery Worker'ов..."
if ! pgrep -f "celery.*worker.*-Q wb_full_history" > /dev/null; then
    echo "Запуск Celery Worker для full_history..."
    activate_backend_venv
    
    nohup celery -A app.celery_app worker --loglevel=info --concurrency=1 -Q wb_full_history > /tmp/celery_full_history.log 2>&1 &
    CELERY_FULL_HISTORY_PID=$!
    echo "Celery Worker full_history запущен (PID: $CELERY_FULL_HISTORY_PID)"
    echo "Логи: /tmp/celery_full_history.log"
    
    cd "$PROJECT_ROOT"
    sleep 3
else
    echo -e "${YELLOW}⚠️  Celery Worker full_history уже запущен${NC}"
fi

if ! pgrep -f "celery.*worker.*-Q wb_incremental,wb_corrections,seller_safety,default" > /dev/null; then
    echo "Запуск Celery Worker для regular задач..."
    activate_backend_venv

    nohup celery -A app.celery_app worker --loglevel=info --concurrency=4 -Q wb_incremental,wb_corrections,seller_safety,default > /tmp/celery_regular.log 2>&1 &
    CELERY_REGULAR_PID=$!
    echo "Celery Worker regular запущен (PID: $CELERY_REGULAR_PID)"
    echo "Логи: /tmp/celery_regular.log"

    cd "$PROJECT_ROOT"
    sleep 3
else
    echo -e "${YELLOW}⚠️  Celery Worker regular уже запущен${NC}"
fi

if pgrep -f "celery.*worker.*-Q wb_full_history" > /dev/null; then
    echo -e "${GREEN}✅ Celery Worker full_history работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить Celery Worker full_history${NC}"
    echo "Логи: /tmp/celery_full_history.log"
fi

if pgrep -f "celery.*worker.*-Q wb_incremental,wb_corrections,seller_safety,default" > /dev/null; then
    echo -e "${GREEN}✅ Celery Worker regular работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить Celery Worker regular${NC}"
    echo "Логи: /tmp/celery_regular.log"
fi

# Шаг 6: Запуск Celery Beat
echo ""
echo "📋 Шаг 6: Запуск Celery Beat..."
if ! pgrep -f "celery.*beat" > /dev/null; then
    echo "Запуск Celery Beat..."
    activate_backend_venv
    
    nohup celery -A app.celery_app beat --loglevel=info > /tmp/celery_beat.log 2>&1 &
    CELERY_BEAT_PID=$!
    echo "Celery Beat запущен (PID: $CELERY_BEAT_PID)"
    echo "Логи: /tmp/celery_beat.log"
    
    cd "$PROJECT_ROOT"
    sleep 2
else
    echo -e "${YELLOW}⚠️  Celery Beat уже запущен${NC}"
fi

if pgrep -f "celery.*beat" > /dev/null; then
    echo -e "${GREEN}✅ Celery Beat работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить Celery Beat${NC}"
    echo "Логи: /tmp/celery_beat.log"
fi

# Шаг 7: Telegram Bot
echo ""
echo "📋 Шаг 7: Запуск Telegram Bot..."
if [ -n "$TELEGRAM_BOT_TOKEN" ]; then
    if ! pgrep -f "run_telegram_bot.py" > /dev/null; then
        echo "Запуск Telegram Bot..."
        cd backend
        activate_backend_venv

        nohup python run_telegram_bot.py > /tmp/telegram_bot.log 2>&1 &
        TELEGRAM_BOT_PID=$!
        echo $TELEGRAM_BOT_PID > /tmp/telegram_bot.pid
        echo "Telegram Bot запущен (PID: $TELEGRAM_BOT_PID)"
        echo "Логи: /tmp/telegram_bot.log"

        cd "$PROJECT_ROOT"
        sleep 2
    else
        echo -e "${YELLOW}⚠️  Telegram Bot уже запущен${NC}"
    fi

    if pgrep -f "run_telegram_bot.py" > /dev/null; then
        echo -e "${GREEN}✅ Telegram Bot работает${NC}"
    else
        echo -e "${RED}❌ Не удалось запустить Telegram Bot${NC}"
        echo "Логи: /tmp/telegram_bot.log"
    fi
else
    echo -e "${YELLOW}⚠️  Telegram Bot пропущен (TELEGRAM_BOT_TOKEN не задан)${NC}"
fi

# Шаг 8: Запуск Frontend
echo ""
echo "📋 Шаг 8: Запуск Frontend..."
if ! check_http "http://localhost:9002"; then
    echo "Запуск Frontend..."

    stop_stale_process "next dev" "Frontend"

    if [ ! -d "$PROJECT_ROOT/node_modules" ]; then
        echo "Установка зависимостей Frontend..."
        npm install
    fi

    nohup npm run dev > /tmp/frontend.log 2>&1 &
    FRONTEND_PID=$!
    echo "Frontend запущен (PID: $FRONTEND_PID)"
    echo "Логи: /tmp/frontend.log"

    if ! wait_for_http "http://localhost:9002" 15 "Frontend"; then
        echo -e "${YELLOW}⚠️  Frontend не успел подняться за отведенное время${NC}"
    fi
fi

if check_http "http://localhost:9002"; then
    echo -e "${GREEN}✅ Frontend работает${NC}"
else
    echo -e "${YELLOW}⚠️  Frontend запускается (может потребоваться больше времени)${NC}"
    echo "Логи: /tmp/frontend.log"
fi

# Финальная проверка
echo ""
echo "================================"
echo "🔍 ФИНАЛЬНАЯ ПРОВЕРКА"
echo "================================"
python backend/tests/integration/health_check.py

if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}🎉 ПРОЕКТ УСПЕШНО ЗАПУЩЕН!${NC}"
    echo ""
    echo "Доступные URL:"
    echo "  - Backend API:    http://localhost:8000"
    echo "  - API Документация: http://localhost:8000/docs"
    echo "  - Frontend:       http://localhost:9002"
    echo ""
    echo "Логи:"
    echo "  - Backend:       /tmp/backend.log"
    echo "  - Celery Worker: /tmp/celery_worker.log"
    echo "  - Celery Beat:   /tmp/celery_beat.log"
    echo "  - Telegram Bot:  /tmp/telegram_bot.log"
    echo ""
    echo "Для остановки сервисов:"
    echo "  ./stop_all.sh"
else
    echo ""
    echo -e "${RED}❌ НЕКОТОРЫЕ СЕРВИСЫ НЕ ЗАПУЩЕНЫ${NC}"
    echo "Проверьте логи:"
    echo "  - Backend:       /tmp/backend.log"
    echo "  - Celery Worker: /tmp/celery_worker.log"
    echo "  - Celery Beat:   /tmp/celery_beat.log"
    echo "  - Telegram Bot:  /tmp/telegram_bot.log"
    exit 1
fi
