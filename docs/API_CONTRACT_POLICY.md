# API Contract Policy (OpenAPI SSOT)

## Канонический источник
- Единственный нормативный источник API-контракта: OpenAPI схема (`/openapi.json`).
- Любые endpoint-level контракты (параметры, request/response схемы) считаются валидными только в OpenAPI.

## Что разрешено в markdown
- Обзор API, бизнес-контекст, примеры пользовательских сценариев.
- Migration notes и deprecation-заметки.
- Ссылки на OpenAPI/Swagger/ReDoc.

## Что запрещено в markdown
- Ручное дублирование contract-полей endpoint'ов, которые уже описаны в OpenAPI.
- Независимое сопровождение копий схем request/response вне OpenAPI.

## Contract Drift
- Любое расхождение между кодом endpoint'ов и OpenAPI фиксируется как contract drift.
- При обнаружении drift релиз считается неготовым до устранения расхождения.

## Frontend Type Mirror
- TypeScript-типы в `src/types/api/*` — только frontend-зеркало OpenAPI/Pydantic схем.
- Публичный frontend API facade: `src/lib/api.ts`.
- Доменные клиенты: `src/lib/api/*`.
- При изменении frontend API слоя нужно запускать `npm run test:api-boundaries`, чтобы transport-логика и ручные типы не вернулись в монолитные фасады.
- Запрещено добавлять новые endpoint-level контракты только во frontend-типах без соответствующего backend schema/OpenAPI источника.

## Docs Index Gate
- `docs/README.md` обязан содержать ссылки на governance-документы:
  - `API_CONTRACT_POLICY.md`
  - `API_BREAKING_CHANGES_POLICY.md`
  - `ARCHITECTURE_BOUNDARIES.md`
- Проверка выполняется тестом `backend/app/api/tests/test_docs_index_consistency.py`.
