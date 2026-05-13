# Интеграция фронтенда с бэкендом

Фронтенд Next.js работает с FastAPI через доменный API-клиент. Публичный импорт для экранов остается стабильным:

```typescript
import { api } from "@/lib/api"
```

## Структура API-клиента

| Слой | Файлы | Роль |
| --- | --- | --- |
| Публичный фасад | `src/lib/api.ts` | Совместимость для импортов `@/lib/api` |
| Сборка клиента | `src/lib/api/index.ts` | Собирает `api.auth`, `api.wb`, `api.dashboard` и другие домены |
| Transport | `src/lib/api/client.ts` | `fetch`, `credentials: 'include'`, `ApiError`, JSON parsing |
| Доменные методы | `src/lib/api/*.ts` | Методы конкретных API зон без UI-логики |
| Типы контрактов | `src/types/api/*.ts` | Request/response типы по доменам |
| Совместимость типов | `src/types/api-contract.ts` | Реэкспорт доменных типов для старых импортов |

## Домены

- `api.auth.*` — login/register/me/logout/onboarding
- `api.wb.*` — WB аккаунты, sync tasks, classification audit
- `api.dashboard.*` — dashboard v2/overview endpoints
- `api.costPrices.*` — справочник себестоимости и CSV upload
- `api.telegram.*` — привязка Telegram
- `api.notifications.*` — настройки, история, inbox действия
- `api.users.*` — admin users и impersonation
- `api.adminDashboard.*` — admin health summary
- `api.settings.*` — KPI thresholds

## Аутентификация

Backend выставляет JWT в HttpOnly cookie. Frontend не читает и не хранит access token в `localStorage`.

Правила клиента:

- `src/lib/api/client.ts` всегда отправляет `credentials: 'include'`
- `api.auth.login()` использует `application/x-www-form-urlencoded`, cookie выставляет backend
- `checkAuth()` проверяет сессию через `api.auth.getMe()`
- при 401/ошибке auth UI должен перенаправлять пользователя на страницу входа

## Работа с контрактами

Канонический контракт endpoint'ов — FastAPI/OpenAPI и Pydantic-схемы в `backend/app/schemas`. Frontend-типы в `src/types/api/*` являются ручным зеркалом для TypeScript и не должны становиться независимым источником истины.

При изменении API:

1. обновить backend schema/router/service
2. обновить соответствующий файл в `src/types/api/*`
3. обновить доменный клиент в `src/lib/api/*`
4. проверить тонкие фасады командой `npm run test:api-boundaries`
5. прогнать `npm run typecheck` и `npm run lint`

## Пример

```typescript
import { api, type DashboardOverviewRequest } from "@/lib/api"

const payload: DashboardOverviewRequest = {
  period: { from: "2026-05-01", to: "2026-05-13" },
  compare: "previous_period",
}

const overview = await api.dashboard.getOverview(payload)
```

## Dashboard рекомендации

`api.dashboard.getOverview()` возвращает рекомендации в `summary.priority_actions`.
Они собираются на backend из уже рассчитанных KPI, waterfall, структуры расходов, top leaks, рекламы и динамики продаж.
Frontend должен показывать не только заголовок и описание, но и доказательства, конкретные шаги и уровень уверенности.
Если меняется форма рекомендаций, сначала обновите Pydantic schema, затем `src/types/api/dashboard.ts` и UI-компонент `src/components/dashboard/dashboard-summary-cards.tsx`.

## Boundary test

`npm run test:api-boundaries` проверяет, что:

- `src/lib/api.ts` и `src/types/api-contract.ts` остаются тонкими фасадами
- API-клиент разбит по доменам
- transport-логика не возвращается в публичный фасад
- старые frontend-типы `SalesData` и `DashboardKPIs` не возвращаются в ручной контракт
