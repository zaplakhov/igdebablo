# API: навигация и правила

Этот документ не дублирует endpoint-контракты. Канонический источник API — FastAPI OpenAPI схема, Swagger и ReDoc:

- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Backend schemas: `backend/app/schemas/`
- Backend routers: `backend/app/api/`

## Auth

Основной frontend flow использует HttpOnly cookies:

1. `POST /api/auth/login` принимает form-urlencoded `username` и `password`.
2. Backend выставляет auth cookie.
3. Frontend API-клиент отправляет запросы с `credentials: 'include'`.
4. Frontend не хранит JWT в `localStorage`.

Backend dependency layer также умеет принимать `Authorization: Bearer ...` для ручных backend-тестов, но это не основной browser flow.

## Frontend API client

Читайте [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md).

Ключевые файлы:

- `src/lib/api.ts` — публичный фасад `@/lib/api`
- `src/lib/api/*` — доменные клиенты
- `src/lib/api/client.ts` — transport и `ApiError`
- `src/types/api/*` — TypeScript зеркало backend контрактов
- `src/types/api-contract.ts` — совместимый фасад типов

## Contract governance

Перед изменением публичного API:

1. Прочитайте [API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md).
2. Обновите backend schema/router/service.
3. Обновите frontend domain client/type mirror, если endpoint используется в UI.
4. Запустите:

```bash
npm run test:api-boundaries
npm run typecheck
npm run lint
```

## Dashboard API

Для UI dashboard основной агрегированный endpoint — `POST /api/v1/dashboard/overview`. Он заменяет россыпь старых dashboard-запросов на один payload: summary, waterfall, expenses, top leaks, ads mini PnL и sales dynamics.

Рекомендации первого экрана живут в `summary.priority_actions` и строятся без AI-генерации: backend связывает просевшие KPI с top leaks, waterfall, расходами, рекламой и динамикой продаж. UI должен показывать рекомендации как диагноз с фактами и действиями, а не как общий список метрик для проверки.

## Wildberries sync

Для WB сценариев используйте:

- `POST /api/wb/accounts` — подключить аккаунт и создать sync task
- `GET /api/wb/accounts` — список аккаунтов
- `GET /api/wb/sync-tasks` — последние sync tasks
- `GET /api/wb/sync-tasks/{task_id}` — статус конкретной задачи
- `GET /api/v1/wb/classification-audit` — аудит классификации PnL строк

Практический сценарий с реальным WB токеном: [TESTING_WB.md](TESTING_WB.md).
