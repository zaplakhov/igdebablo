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

## Docs Index Gate
- `docs/README.md` обязан содержать ссылки на governance-документы:
  - `API_CONTRACT_POLICY.md`
  - `API_BREAKING_CHANGES_POLICY.md`
  - `ARCHITECTURE_BOUNDARIES.md`
- Проверка выполняется тестом `backend/app/api/tests/test_docs_index_consistency.py`.
