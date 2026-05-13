# Практический API guide

Для точных request/response полей используйте Swagger/ReDoc (`/docs`, `/redoc`). Этот файл описывает только рабочий маршрут и не является контрактом.

## Локальный запуск

```bash
make start
make health
```

URL:

- Frontend: `http://localhost:9002`
- Backend: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`

## Browser/frontend flow

Frontend должен работать через общий клиент:

```typescript
import { api } from "@/lib/api"

const user = await api.auth.getMe()
const overview = await api.dashboard.getOverview({
  period: { from: "2026-05-01", to: "2026-05-13" },
  compare: "previous_period",
})
```

Auth cookie выставляет backend. Не добавляйте хранение JWT в `localStorage`.

## cURL с cookie jar

```bash
COOKIE_JAR=/tmp/igdebablo.cookies

curl -c "$COOKIE_JAR" -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=test@example.com&password=password123"

curl -b "$COOKIE_JAR" http://localhost:8000/api/auth/me

curl -b "$COOKIE_JAR" http://localhost:8000/api/wb/accounts
```

## Dashboard overview

```bash
curl -b "$COOKIE_JAR" -X POST http://localhost:8000/api/v1/dashboard/overview \
  -H "Content-Type: application/json" \
  -d '{
    "period": {"from": "2026-05-01", "to": "2026-05-13"},
    "compare": "previous_period"
  }'
```

В dashboard UI рекомендации берутся из `summary.priority_actions`. Это не AI-текст: backend собирает их по расчетным правилам из KPI, top leaks, waterfall, расходов, рекламы и динамики продаж.

## Перед изменением API клиента

```bash
npm run test:api-boundaries
npm run typecheck
npm run lint
```
