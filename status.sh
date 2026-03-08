#!/bin/bash
#
# Скрипт для отображения статуса всех сервисов приложения
# Показывает детальную информацию о состоянии каждого компонента
#

# Цвета
GREEN='\033[92m'
YELLOW='\033[93m'
RED='\033[91m'
BLUE='\033[94m'
CYAN='\033[96m'
NC='\033[0m'
BOLD='\033[1m'

get_listen_pid() {
    local port=$1
    lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null | head -1
}

# Функция для форматирования времени
format_uptime() {
    local seconds=$1
    if [ -z "$seconds" ] || [ "$seconds" -eq 0 ]; then
        echo "N/A"
        return
    fi
    
    local days=$((seconds / 86400))
    local hours=$(((seconds % 86400) / 3600))
    local minutes=$(((seconds % 86400 % 3600) / 60))
    
    if [ $days -gt 0 ]; then
        echo "${days}д ${hours}ч ${minutes}м"
    elif [ $hours -gt 0 ]; then
        echo "${hours}ч ${minutes}м"
    else
        echo "${minutes}м"
    fi
}

# Функция для получения PID процесса
get_pid() {
    local pattern=$1
    pgrep -f "$pattern" | head -1
}

# Функция для получения времени работы процесса
get_uptime() {
    local pid=$1
    if [ -z "$pid" ]; then
        echo "0"
        return
    fi
    
    if ps -p "$pid" > /dev/null 2>&1; then
        local start_time=$(ps -p "$pid" -o lstart= 2>/dev/null | xargs)
        if [ -n "$start_time" ]; then
            local start_epoch=$(date -j -f "%a %b %d %H:%M:%S %Y" "$start_time" "+%s" 2>/dev/null || echo "0")
            local now_epoch=$(date +%s)
            echo $((now_epoch - start_epoch))
        else
            echo "0"
        fi
    else
        echo "0"
    fi
}

# Функция для проверки HTTP endpoint
check_http() {
    local url=$1
    curl -s --max-time 5 "$url" > /dev/null 2>&1
}

echo ""
echo -e "${BOLD}${CYAN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}${CYAN}║  📊 СТАТУС ПРИЛОЖЕНИЯ 'И ГДЕ БАБЛО?'                      ║${NC}"
echo -e "${BOLD}${CYAN}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

# 1. PostgreSQL
echo -e "${BOLD}📦 PostgreSQL${NC}"
echo "────────────────────────────────────────────────────────────"
if pg_isready -h localhost -U deniszaplakhov > /dev/null 2>&1; then
    # Пытаемся найти PID через lsof
    POSTGRES_PID=$(lsof -ti :5432 2>/dev/null | head -1)
    if [ -z "$POSTGRES_PID" ]; then
        # Альтернативный способ через pgrep
        POSTGRES_PID=$(pgrep -f "postgres.*5432" | head -1)
    fi
    
    POSTGRES_UPTIME=$(get_uptime "$POSTGRES_PID")
    echo -e "  Статус:     ${GREEN}✅ Работает${NC}"
    echo -e "  Порт:       ${CYAN}5432${NC}"
    if [ -n "$POSTGRES_PID" ]; then
        echo -e "  PID:        ${CYAN}$POSTGRES_PID${NC}"
        echo -e "  Время работы: ${CYAN}$(format_uptime $POSTGRES_UPTIME)${NC}"
    else
        echo -e "  PID:        ${YELLOW}Не определен${NC}"
    fi
else
    echo -e "  Статус:     ${RED}❌ Не работает${NC}"
fi
echo ""

# 2. Redis
echo -e "${BOLD}📦 Redis${NC}"
echo "────────────────────────────────────────────────────────────"
REDIS_PID=$(get_pid "redis-server")
if redis-cli ping > /dev/null 2>&1; then
    REDIS_UPTIME=$(get_uptime "$REDIS_PID")
    echo -e "  Статус:     ${GREEN}✅ Работает${NC}"
    echo -e "  Порт:       ${CYAN}6379${NC}"
    if [ -n "$REDIS_PID" ]; then
        echo -e "  PID:        ${CYAN}$REDIS_PID${NC}"
        echo -e "  Время работы: ${CYAN}$(format_uptime $REDIS_UPTIME)${NC}"
    fi
    # Показываем информацию о памяти
    REDIS_INFO=$(redis-cli INFO memory 2>/dev/null | grep "used_memory_human" | cut -d: -f2 | tr -d '\r')
    if [ -n "$REDIS_INFO" ]; then
        echo -e "  Использовано памяти: ${CYAN}$REDIS_INFO${NC}"
    fi
else
    echo -e "  Статус:     ${RED}❌ Не работает${NC}"
fi
echo ""

# 3. Backend API
echo -e "${BOLD}📦 Backend API${NC}"
echo "────────────────────────────────────────────────────────────"
BACKEND_PID=$(get_pid "python.*run.py")
BACKEND_PORT_PID=$(get_listen_pid 8000)
if [ -z "$BACKEND_PID" ] && [ -n "$BACKEND_PORT_PID" ]; then
    BACKEND_PID="$BACKEND_PORT_PID"
fi

if [ -n "$BACKEND_PID" ] && check_http "http://localhost:8000/health"; then
    BACKEND_UPTIME=$(get_uptime "$BACKEND_PID")
    echo -e "  Статус:     ${GREEN}✅ Работает${NC}"
    echo -e "  URL:        ${CYAN}http://localhost:8000${NC}"
    echo -e "  Порт:       ${CYAN}8000${NC}"
    echo -e "  PID:        ${CYAN}$BACKEND_PID${NC}"
    echo -e "  Время работы: ${CYAN}$(format_uptime $BACKEND_UPTIME)${NC}"
    
    # Проверяем размер лог файла
    if [ -f "/tmp/backend.log" ]; then
        LOG_SIZE=$(ls -lh /tmp/backend.log | awk '{print $5}')
        echo -e "  Размер лога: ${CYAN}$LOG_SIZE${NC}"
    fi
else
    echo -e "  Статус:     ${RED}❌ Не работает${NC}"
    if [ -n "$BACKEND_PID" ]; then
        echo -e "  PID найден: ${YELLOW}$BACKEND_PID${NC} (но не отвечает на запросы)${NC}"
    elif [ -n "$BACKEND_PORT_PID" ]; then
        echo -e "  Порт 8000 занят PID: ${YELLOW}$BACKEND_PORT_PID${NC}"
    fi
fi
echo ""

# 4. Frontend
echo -e "${BOLD}📦 Frontend (Next.js)${NC}"
echo "────────────────────────────────────────────────────────────"
FRONTEND_PID=$(get_pid "next dev")
FRONTEND_PORT_PID=$(get_listen_pid 9002)
if [ -z "$FRONTEND_PID" ] && [ -n "$FRONTEND_PORT_PID" ]; then
    FRONTEND_PID="$FRONTEND_PORT_PID"
fi

if [ -n "$FRONTEND_PID" ] && check_http "http://localhost:9002"; then
    FRONTEND_UPTIME=$(get_uptime "$FRONTEND_PID")
    echo -e "  Статус:     ${GREEN}✅ Работает${NC}"
    echo -e "  URL:        ${CYAN}http://localhost:9002${NC}"
    echo -e "  Порт:       ${CYAN}9002${NC}"
    echo -e "  PID:        ${CYAN}$FRONTEND_PID${NC}"
    echo -e "  Время работы: ${CYAN}$(format_uptime $FRONTEND_UPTIME)${NC}"
    if [ -f "/tmp/frontend.log" ]; then
        LOG_SIZE=$(ls -lh /tmp/frontend.log | awk '{print $5}')
        echo -e "  Размер лога: ${CYAN}$LOG_SIZE${NC}"
    fi
else
    echo -e "  Статус:     ${RED}❌ Не работает${NC}"
    if [ -n "$FRONTEND_PID" ]; then
        echo -e "  PID найден: ${YELLOW}$FRONTEND_PID${NC} (но не отвечает на запросы)${NC}"
    elif [ -n "$FRONTEND_PORT_PID" ]; then
        echo -e "  Порт 9002 занят PID: ${YELLOW}$FRONTEND_PORT_PID${NC}"
    fi
fi
echo ""

# 5. Celery Worker
echo -e "${BOLD}📦 Celery Worker${NC}"
echo "────────────────────────────────────────────────────────────"
CELERY_WORKER_PIDS=($(pgrep -f "celery.*worker"))
if [ ${#CELERY_WORKER_PIDS[@]} -gt 0 ]; then
    FIRST_WORKER_PID=${CELERY_WORKER_PIDS[0]}
    WORKER_UPTIME=$(get_uptime "$FIRST_WORKER_PID")
    echo -e "  Статус:     ${GREEN}✅ Работает${NC}"
    echo -e "  Процессов:  ${CYAN}${#CELERY_WORKER_PIDS[@]}${NC}"
    echo -e "  PID (первый): ${CYAN}$FIRST_WORKER_PID${NC}"
    echo -e "  Время работы: ${CYAN}$(format_uptime $WORKER_UPTIME)${NC}"
    
    # Показываем все PID
    if [ ${#CELERY_WORKER_PIDS[@]} -gt 1 ]; then
        echo -e "  Все PID:    ${CYAN}${CELERY_WORKER_PIDS[*]}${NC}"
    fi
    
    # Проверяем размер лог файла
    if [ -f "/tmp/celery_worker.log" ]; then
        LOG_SIZE=$(ls -lh /tmp/celery_worker.log | awk '{print $5}')
        echo -e "  Размер лога: ${CYAN}$LOG_SIZE${NC}"
    fi
else
    echo -e "  Статус:     ${RED}❌ Не работает${NC}"
fi
echo ""

# 6. Celery Beat
echo -e "${BOLD}📦 Celery Beat${NC}"
echo "────────────────────────────────────────────────────────────"
CELERY_BEAT_PID=$(get_pid "celery.*beat")
if [ -n "$CELERY_BEAT_PID" ]; then
    BEAT_UPTIME=$(get_uptime "$CELERY_BEAT_PID")
    echo -e "  Статус:     ${GREEN}✅ Работает${NC}"
    echo -e "  PID:        ${CYAN}$CELERY_BEAT_PID${NC}"
    echo -e "  Время работы: ${CYAN}$(format_uptime $BEAT_UPTIME)${NC}"
    
    # Проверяем размер лог файла
    if [ -f "/tmp/celery_beat.log" ]; then
        LOG_SIZE=$(ls -lh /tmp/celery_beat.log | awk '{print $5}')
        echo -e "  Размер лога: ${CYAN}$LOG_SIZE${NC}"
    fi
else
    echo -e "  Статус:     ${RED}❌ Не работает${NC}"
fi
echo ""

# Итоговая статистика
echo -e "${BOLD}${CYAN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}${CYAN}║  📈 ИТОГОВАЯ СТАТИСТИКА                                   ║${NC}"
echo -e "${BOLD}${CYAN}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

WORKING=0
TOTAL=6

pg_isready -h localhost -U deniszaplakhov > /dev/null 2>&1 && WORKING=$((WORKING + 1))
redis-cli ping > /dev/null 2>&1 && WORKING=$((WORKING + 1))
[ -n "$BACKEND_PID" ] && check_http "http://localhost:8000/health" && WORKING=$((WORKING + 1))
[ -n "$FRONTEND_PID" ] && check_http "http://localhost:9002" && WORKING=$((WORKING + 1))
[ ${#CELERY_WORKER_PIDS[@]} -gt 0 ] && WORKING=$((WORKING + 1))
[ -n "$CELERY_BEAT_PID" ] && WORKING=$((WORKING + 1))

PERCENTAGE=$((WORKING * 100 / TOTAL))

if [ $WORKING -eq $TOTAL ]; then
    echo -e "  Статус: ${GREEN}✅ ВСЕ СЕРВИСЫ РАБОТАЮТ ($WORKING/$TOTAL)${NC}"
elif [ $WORKING -ge 4 ]; then
    echo -e "  Статус: ${YELLOW}⚠️  БОЛЬШИНСТВО СЕРВИСОВ РАБОТАЕТ ($WORKING/$TOTAL, ${PERCENTAGE}%)${NC}"
else
    echo -e "  Статус: ${RED}❌ МНОГИЕ СЕРВИСЫ НЕ РАБОТАЮТ ($WORKING/$TOTAL, ${PERCENTAGE}%)${NC}"
fi

echo ""
echo -e "${BOLD}🔗 Быстрые ссылки:${NC}"
echo -e "  • Backend API:    ${CYAN}http://localhost:8000${NC}"
echo -e "  • API Docs:       ${CYAN}http://localhost:8000/docs${NC}"
echo -e "  • Frontend:       ${CYAN}http://localhost:9002${NC}"
echo ""

echo -e "${BOLD}📝 Логи:${NC}"
echo -e "  • Backend:       ${CYAN}/tmp/backend.log${NC}"
echo -e "  • Celery Worker: ${CYAN}/tmp/celery_worker.log${NC}"
echo -e "  • Celery Beat:   ${CYAN}/tmp/celery_beat.log${NC}"
echo -e "  • Frontend:      ${CYAN}/tmp/frontend.log${NC}"
echo ""

echo -e "${BOLD}⚙️  Управление:${NC}"
echo -e "  • Запуск:        ${CYAN}./start_all.sh${NC}"
echo -e "  • Остановка:     ${CYAN}./stop_all.sh${NC}"
echo -e "  • Статус:        ${CYAN}./status.sh${NC}"
echo ""
