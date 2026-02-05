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
if ! curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "Запуск Backend API..."
    
    # Проверяем, запущен ли уже
    if pgrep -f "python.*run.py" > /dev/null; then
        echo -e "${YELLOW}⚠️  Backend уже запущен${NC}"
    else
        cd backend
        
        # Проверка виртуального окружения
        if [ ! -d "venv" ]; then
            echo "Создание виртуального окружения..."
            python3 -m venv venv
        fi
        
        # Активация и запуск
        source venv/bin/activate
        pip install -q -r requirements.txt
        
        # Запуск в фоне
        nohup python run.py > /tmp/backend.log 2>&1 &
        BACKEND_PID=$!
        echo "Backend запущен (PID: $BACKEND_PID)"
        echo "Логи: /tmp/backend.log"
        
        cd ..
        
        # Ожидание готовности
        echo "Ожидание готовности Backend..."
        for i in {1..10}; do
            sleep 2
            if curl -s http://localhost:8000/health > /dev/null 2>&1; then
                echo -e "${GREEN}✅ Backend готов${NC}"
                break
            fi
            echo "  Ожидание... ($i/10)"
        done
    fi
fi

if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Backend работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить Backend${NC}"
    echo "Логи: /tmp/backend.log"
    exit 1
fi

# Шаг 5: Запуск Celery Worker
echo ""
echo "📋 Шаг 5: Запуск Celery Worker..."
if ! pgrep -f "celery.*worker" > /dev/null; then
    echo "Запуск Celery Worker..."
    cd backend
    source venv/bin/activate
    
    nohup celery -A app.celery_app worker --loglevel=info > /tmp/celery_worker.log 2>&1 &
    CELERY_WORKER_PID=$!
    echo "Celery Worker запущен (PID: $CELERY_WORKER_PID)"
    echo "Логи: /tmp/celery_worker.log"
    
    cd ..
    sleep 3
else
    echo -e "${YELLOW}⚠️  Celery Worker уже запущен${NC}"
fi

if pgrep -f "celery.*worker" > /dev/null; then
    echo -e "${GREEN}✅ Celery Worker работает${NC}"
else
    echo -e "${RED}❌ Не удалось запустить Celery Worker${NC}"
    echo "Логи: /tmp/celery_worker.log"
fi

# Шаг 6: Запуск Celery Beat
echo ""
echo "📋 Шаг 6: Запуск Celery Beat..."
if ! pgrep -f "celery.*beat" > /dev/null; then
    echo "Запуск Celery Beat..."
    cd backend
    source venv/bin/activate
    
    nohup celery -A app.celery_app beat --loglevel=info > /tmp/celery_beat.log 2>&1 &
    CELERY_BEAT_PID=$!
    echo "Celery Beat запущен (PID: $CELERY_BEAT_PID)"
    echo "Логи: /tmp/celery_beat.log"
    
    cd ..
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

# Шаг 7: Запуск Frontend
echo ""
echo "📋 Шаг 7: Запуск Frontend..."
if ! curl -s http://localhost:9002 > /dev/null 2>&1; then
    echo "Запуск Frontend..."
    
    # Проверяем, запущен ли уже
    if pgrep -f "next dev" > /dev/null; then
        echo -e "${YELLOW}⚠️  Frontend уже запущен${NC}"
    else
        # Проверяем наличие node_modules
        if [ ! -d "node_modules" ]; then
            echo "Установка зависимостей Frontend..."
            npm install
        fi
        
        # Запуск в фоне
        nohup npm run dev > /tmp/frontend.log 2>&1 &
        FRONTEND_PID=$!
        echo "Frontend запущен (PID: $FRONTEND_PID)"
        echo "Логи: /tmp/frontend.log"
        
        # Ожидание готовности
        echo "Ожидание готовности Frontend..."
        for i in {1..15}; do
            sleep 2
            if curl -s http://localhost:9002 > /dev/null 2>&1; then
                echo -e "${GREEN}✅ Frontend готов${NC}"
                break
            fi
            echo "  Ожидание... ($i/15)"
        done
    fi
fi

if curl -s http://localhost:9002 > /dev/null 2>&1; then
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
    exit 1
fi
