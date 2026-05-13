# Документация проекта

Этот файл — стартовая карта для людей и агентских инструментов. Цель: быстро понять, какие документы читать под конкретную задачу, не обходя весь каталог `docs/`.

## Быстрый маршрут

1. Проверить текущее окружение: [QUICK_START.md](QUICK_START.md), затем [SCRIPTS.md](SCRIPTS.md).
2. Если меняется код: [DEVELOPMENT.md](DEVELOPMENT.md), [ARCHITECTURE.md](ARCHITECTURE.md), [ARCHITECTURE_BOUNDARIES.md](ARCHITECTURE_BOUNDARIES.md).
3. Если меняется API: [API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md), [API_BREAKING_CHANGES_POLICY.md](API_BREAKING_CHANGES_POLICY.md), [API_CONTRACTS.md](API_CONTRACTS.md), Swagger/ReDoc.
4. Если задача про Wildberries: [WB_CLASSIFICATION.md](WB_CLASSIFICATION.md), [TESTING_WB.md](TESTING_WB.md), [WB_FINANCE_PROD_ROLLOUT.md](WB_FINANCE_PROD_ROLLOUT.md).
5. Перед финальной проверкой: [TESTING.md](TESTING.md), [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Карта кода

| Зона | Где код | Что читать |
| --- | --- | --- |
| Frontend | `src/app`, `src/components`, `src/lib/api.ts`, `src/lib/api/*`, `src/types/api/*` | [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md), [API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md) |
| Backend API | `backend/app/api`, `backend/app/schemas` | [API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md), [API_CONTRACTS.md](API_CONTRACTS.md), Swagger/ReDoc |
| WB accounts/sync/query/KPI | `backend/app/services/wb_*`, `backend/app/tasks/wb_*` | [WB_CLASSIFICATION.md](WB_CLASSIFICATION.md), [TESTING_WB.md](TESTING_WB.md) |
| Database | `backend/app/models`, `backend/alembic` | [DATABASE_RECREATE.md](DATABASE_RECREATE.md), [DEVELOPMENT.md](DEVELOPMENT.md) |
| Async jobs | `backend/app/tasks`, `backend/app/celery_app.py` | [SETUP.md](SETUP.md), [SCRIPTS.md](SCRIPTS.md), [TROUBLESHOOTING.md](TROUBLESHOOTING.md) |
| Telegram | `backend/app/telegram`, `backend/app/api/telegram.py` | [TELEGRAM_BOT_SETUP.md](TELEGRAM_BOT_SETUP.md) |
| Security | auth, tokens, secrets, audit checks | [ENCRYPTION.md](ENCRYPTION.md), [SECURITY_AUDIT.md](SECURITY_AUDIT.md) |

## Задача → Документы

| Если нужно | Читать сначала | Потом проверить |
| --- | --- | --- |
| Запустить проект локально | [QUICK_START.md](QUICK_START.md) | [SETUP.md](SETUP.md), [TROUBLESHOOTING.md](TROUBLESHOOTING.md) |
| Понять команды и логи | [SCRIPTS.md](SCRIPTS.md) | [TESTING.md](TESTING.md) |
| Изменить публичный API | [API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md) | [API_BREAKING_CHANGES_POLICY.md](API_BREAKING_CHANGES_POLICY.md), Swagger/ReDoc |
| Обновить frontend API client | [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md) | `npm run test:api-boundaries`, `src/lib/api/*`, `src/types/api/*` |
| Изменить WB синхронизацию | [WB_CLASSIFICATION.md](WB_CLASSIFICATION.md) | [TESTING_WB.md](TESTING_WB.md), [WB_FINANCE_PROD_ROLLOUT.md](WB_FINANCE_PROD_ROLLOUT.md) |
| Разобраться с Docker/Coolify | [DOCKER.md](DOCKER.md) | [DOCKER_QUICK_START.md](DOCKER_QUICK_START.md), [deployment.md](deployment.md) |
| Пересоздать базу | [DATABASE_RECREATE.md](DATABASE_RECREATE.md) | [SETUP.md](SETUP.md) |
| Проверить feature flags | [FEATURE_FLAGS_ROLLOUT.md](FEATURE_FLAGS_ROLLOUT.md) | [ARCHITECTURE_BOUNDARIES.md](ARCHITECTURE_BOUNDARIES.md) |
| Настроить админа | [ADMIN_SETUP.md](ADMIN_SETUP.md) | [SECURITY_AUDIT.md](SECURITY_AUDIT.md) |
| Настроить Telegram | [TELEGRAM_BOT_SETUP.md](TELEGRAM_BOT_SETUP.md) | [TESTING.md](TESTING.md) |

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

npm run typecheck
npm run lint
npm run test:api-boundaries
npm run test:unit-smoke
```

## Полный список документов

- [ADMIN_SETUP.md](ADMIN_SETUP.md)
- [API_BREAKING_CHANGES_POLICY.md](API_BREAKING_CHANGES_POLICY.md)
- [API_CONTRACTS.md](API_CONTRACTS.md)
- [API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [ARCHITECTURE_BOUNDARIES.md](ARCHITECTURE_BOUNDARIES.md)
- [DATABASE_RECREATE.md](DATABASE_RECREATE.md)
- [DEVELOPMENT.md](DEVELOPMENT.md)
- [DOCKER.md](DOCKER.md)
- [DOCKER_QUICK_START.md](DOCKER_QUICK_START.md)
- [ENCRYPTION.md](ENCRYPTION.md)
- [FEATURE_FLAGS_ROLLOUT.md](FEATURE_FLAGS_ROLLOUT.md)
- [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md)
- [QUICK_START.md](QUICK_START.md)
- [SCRIPTS.md](SCRIPTS.md)
- [SECURITY_AUDIT.md](SECURITY_AUDIT.md)
- [SETUP.md](SETUP.md)
- [TELEGRAM_BOT_SETUP.md](TELEGRAM_BOT_SETUP.md)
- [TESTING.md](TESTING.md)
- [TESTING_WB.md](TESTING_WB.md)
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- [UPGRADE_2026-03.md](UPGRADE_2026-03.md)
- [WB_CLASSIFICATION.md](WB_CLASSIFICATION.md)
- [WB_FINANCE_PROD_ROLLOUT.md](WB_FINANCE_PROD_ROLLOUT.md)
- [api-guide.md](api-guide.md)
- [api.md](api.md)
- [deployment.md](deployment.md)
