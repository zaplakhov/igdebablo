SHELL := /bin/bash

.PHONY: help start stop stop-interactive status restart logs up down ps backend frontend health

help:
	@echo "Доступные команды:"
	@echo "  make start            - запустить все сервисы"
	@echo "  make stop             - остановить сервисы без остановки PostgreSQL/Redis"
	@echo "  make stop-interactive - остановить сервисы с вопросами по PostgreSQL/Redis"
	@echo "  make status           - показать статус всех сервисов"
	@echo "  make restart          - перезапустить сервисы"
	@echo "  make logs             - показать пути к логам"
	@echo "  make backend          - запустить только backend"
	@echo "  make frontend         - запустить только frontend"
	@echo "  make health           - выполнить health-check всех сервисов"
	@echo "  make up               - алиас для make start"
	@echo "  make down             - алиас для make stop"
	@echo "  make ps               - алиас для make status"

start:
	@./start_all.sh

stop:
	@printf "n\nn\n" | ./stop_all.sh

stop-interactive:
	@./stop_all.sh

status:
	@./status.sh

backend:
	@./start_backend.sh

frontend:
	@npm run dev

health:
	@python backend/tests/integration/health_check.py

restart: stop start

logs:
	@echo "Backend:       /tmp/backend.log"
	@echo "Celery Worker: /tmp/celery_worker.log"
	@echo "Celery Beat:   /tmp/celery_beat.log"
	@echo "Frontend:      /tmp/frontend.log"

up: start

down: stop

ps: status
