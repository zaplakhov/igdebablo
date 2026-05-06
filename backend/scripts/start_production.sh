#!/bin/sh
set -eu

echo "Ожидание готовности БД перед запуском backend..."
sleep "${STARTUP_DB_WAIT_SECONDS:-5}"

echo "Применение Alembic миграций..."
alembic upgrade head

echo "Запуск FastAPI backend..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --access-log
