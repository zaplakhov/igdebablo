#!/bin/bash
# Скрипт для создания администратора через Docker

echo "Создание администратора через Docker..."
docker-compose exec backend python scripts/create_admin_simple.py

