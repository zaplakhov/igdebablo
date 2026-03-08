# Документация проекта

## С чего начать

- `QUICK_START.md` — быстрый локальный старт
- `SETUP.md` — полная настройка окружения
- `SCRIPTS.md` — `make`, shell-скрипты и логи
- `TROUBLESHOOTING.md` — диагностика типовых проблем

## Для разработки

- `DEVELOPMENT.md` — структура проекта и рабочий процесс
- `TESTING.md` — тестирование backend, integration и WB-сценариев
- `TESTING_WB.md` — детали ручной проверки Wildberries-интеграции
- `FRONTEND_INTEGRATION.md` — интеграция frontend с backend API

## Для эксплуатации

- `DOCKER.md` — Docker/Coolify сценарии
- `DOCKER_QUICK_START.md` — краткий Docker-гайд
- `deployment.md` — production deployment
- `DATABASE_RECREATE.md` — пересоздание базы

## Для доменной области

- `ARCHITECTURE.md` — архитектура продукта
- `WB_CLASSIFICATION.md` — классификация операций Wildberries
- `ADMIN_SETUP.md` — создание администратора
- `TELEGRAM_BOT_SETUP.md` — настройка Telegram-бота
- `ENCRYPTION.md` — шифрование данных

## Governance и quality

- `API_CONTRACT_POLICY.md`
- `API_BREAKING_CHANGES_POLICY.md`
- `API_CONTRACTS.md`
- `ARCHITECTURE_BOUNDARIES.md`
- `SECURITY_AUDIT.md`
- `FEATURE_FLAGS_ROLLOUT.md`

## Актуальные локальные URL

- Frontend: `http://localhost:9002`
- Backend API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Базовые команды

```bash
make start
make status
make health
make stop
```
