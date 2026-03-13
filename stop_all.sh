#!/bin/bash
#
# Скрипт для остановки всех сервисов проекта
#

echo "🛑 ОСТАНОВКА ПРОЕКТА 'И ГДЕ БАБЛО?'"
echo ""

# Цвета
GREEN='\033[92m'
YELLOW='\033[93m'
NC='\033[0m'

# Остановка Telegram Bot
echo "📋 Остановка Telegram Bot..."
if [ -f /tmp/telegram_bot.pid ]; then
    TELEGRAM_BOT_PID=$(cat /tmp/telegram_bot.pid)
    if ps -p $TELEGRAM_BOT_PID > /dev/null 2>&1; then
        echo "🛑 Остановка Telegram Bot (PID: $TELEGRAM_BOT_PID)..."
        kill $TELEGRAM_BOT_PID
        rm /tmp/telegram_bot.pid
        echo -e "${GREEN}✅ Telegram Bot остановлен${NC}"
    else
        echo -e "${YELLOW}⚠️  Telegram Bot: процесс с PID $TELEGRAM_BOT_PID не запущен${NC}"
        rm /tmp/telegram_bot.pid
    fi
else
    echo -e "${YELLOW}⚠️  Telegram Bot: PID файл не найден (уже остановлен?)${NC}"
fi

# Остановка Backend
echo "📋 Остановка Backend..."
if pgrep -f "python.*run.py" > /dev/null; then
    pkill -f "python.*run.py"
    echo -e "${GREEN}✅ Backend остановлен${NC}"
else
    echo -e "${YELLOW}⚠️  Backend не был запущен${NC}"
fi

# Остановка Celery Worker
echo ""
echo "📋 Остановка Celery Worker..."
if pgrep -f "celery.*worker" > /dev/null; then
    pkill -f "celery.*worker"
    echo -e "${GREEN}✅ Celery Worker остановлен${NC}"
else
    echo -e "${YELLOW}⚠️  Celery Worker не был запущен${NC}"
fi

# Остановка Celery Beat
echo ""
echo "📋 Остановка Celery Beat..."
if pgrep -f "celery.*beat" > /dev/null; then
    pkill -f "celery.*beat"
    echo -e "${GREEN}✅ Celery Beat остановлен${NC}"
else
    echo -e "${YELLOW}⚠️  Celery Beat не был запущен${NC}"
fi

# Остановка Frontend
echo ""
echo "📋 Остановка Frontend..."
if pgrep -f "next dev" > /dev/null; then
    pkill -f "next dev"
    echo -e "${GREEN}✅ Frontend остановлен${NC}"
else
    echo -e "${YELLOW}⚠️  Frontend не был запущен${NC}"
fi

# Остановка PostgreSQL (опционально)
echo ""
read -p "Остановить PostgreSQL? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if pg_isready -h localhost -U deniszaplakhov > /dev/null 2>&1; then
        brew services stop postgresql
        echo -e "${GREEN}✅ PostgreSQL остановлен${NC}"
    else
        echo -e "${YELLOW}⚠️  PostgreSQL не был запущен${NC}"
    fi
fi

# Остановка Redis (опционально)
echo ""
read -p "Остановить Redis? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if redis-cli ping > /dev/null 2>&1; then
        brew services stop redis
        echo -e "${GREEN}✅ Redis остановлен${NC}"
    else
        echo -e "${YELLOW}⚠️  Redis не был запущен${NC}"
    fi
fi

echo ""
echo "================================"
echo -e "${GREEN}🏁 ПРОЕКТ ОСТАНОВЛЕН${NC}"
echo "================================"
echo ""
echo "Для запуска выполните:"
echo "  ./start_all.sh"
