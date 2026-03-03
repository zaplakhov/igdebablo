# API Breaking Changes Policy

## Versioning
- **Path versioning**: `/api/v1`, `/api/v2`.
- Breaking changes запрещены в рамках одной major-версии.
- Любое изменение контракта, нарушающее обратную совместимость, требует новой major-версии API.

## Deprecation Lifecycle

### 1. Пометка endpoint как `deprecated=True`
- Помечайте устаревающие endpoints с помощью параметра `deprecated=True` в декораторе роута.
- Маркер `deprecated=True` автоматически отображается в OpenAPI/Swagger документации.
- Пример:
  ```python
  @router.post("/sync", status_code=status.HTTP_200_OK, deprecated=True)
  async def sync_wb_data(...):
      """Legacy endpoint. Используйте /api/v2/sync/incremental вместо него."""
      ...
  ```

### 2. Публикация migration guide
- Для каждого deprecated endpoint создайте документацию с руководством по миграции.
- Migration guide должен включать:
  - Описание причины deprecation
  - Заменяемый endpoint и его путь
  - Примеры запросов/ответов в старом и новом форматах
  - Инструкции по переходу
- Файл: `docs/migrations/{endpoint_name}_deprecation.md`

### 3. Указание sunset date (>= 6 месяцев)
- Минимальное deprecation-окно: 6 месяцев с момента пометки как deprecated.
- Sunset date может быть увеличен для endpoints с широким использованием.
- Sunset date фиксируется в migration guide и в комментариях кода.
- Пример:
  ```python
  @router.post("/sync", deprecated=True)
  async def sync_wb_data(...):
      """
      Legacy endpoint - sunset: 2026-09-03

      Этот endpoint будет удален 2026-09-03.
      Используйте /api/v2/sync/incremental вместо него.
      """
      ...
  ```

### 4. Удаление только после deprecation-окна
- Удаление deprecated endpoint возможно только после истечения sunset date.
- Перед удалением необходимо:
  - Проверить использование endpoint'а в клиентских приложениях
  - Получить подтверждение от stakeholders об отсутствии зависимостей
  - Создать issue для отслеживания удаления

## Compatibility Gate

### Перед релизом обязателен OpenAPI diff
- Инструмент: `oasdiff` или аналог.
- Diff сравнивает предыдущую версию OpenAPI с текущей.
- Обязательные проверки:
  - Удаление полей в request/response схемах
  - Изменение типа полей (string -> int)
  - Обязательные поля стали optional (OK для обратной совместимости)
  - Optional поля стали обязательными (BLOCKER)
  - Изменение status codes
  - Удаление endpoints (BLOCKER если не deprecated)

### Breaking diff блокирует выпуск
- Любой breaking change останавливает релиз до исправления.
- Breaking change требует:
  1. Создания новой major-версии endpoint
  2. Отправки deprecation notice для старого endpoint
  3. Обновления migration guide

## Категории Breaking Changes

### Блокирующие изменения (требуют major-версии)
- Удаление endpoint (без deprecation)
- Удаление обязательного поля в request
- Добавление обязательного поля в request
- Изменение типа поля (int <-> string)
- Изменение формата поля (date <-> datetime)
- Изменение HTTP status code для существующего endpoint
- Изменение семантики поля (reverse boolean)

### Неблокирующие изменения (в рамках minor-версии)
- Добавление новых endpoints
- Добавление новых необязательных полей в request
- Добавление новых полей в response
- Обязательные поля стали optional (расширение API)
- Добавление нового значения в enum
- Изменение текстовых описаний в документации

## Процесс внесения Breaking Changes

1. **Оценка влияния**
   - Анализ используемых endpoint'ов в клиентах
   - Оценка объема изменений в frontend/backend коде

2. **Планирование версии**
   - Определение major-версии для breaking change
   - Выбор даты sunset для старого endpoint

3. **Реализация**
   - Создание нового endpoint с новой версией пути
   - Пометка старого endpoint как `deprecated=True`
   - Создание migration guide

4. **Тестирование**
   - Убедиться что старый endpoint продолжает работать
   - Протестировать новый endpoint
   - Проверить OpenAPI diff

5. **Коммуникация**
   - Отправка notice команде
   - Обновление документации

6. **Мониторинг**
   - Отслеживание использования старого endpoint
   - Сбор обратной связи

7. **Удаление**
   - После sunset date и подтверждения отсутствия зависимостей
   - Удаление старого endpoint
   - Обновление документации

## Исключения

### Критические исправления безопасности
- Для security fixes возможно сокращение deprecation-окна.
- Требуется утверждение от tech lead и product owner.
- Обязательна явная коммуникация с пользователями.

### Временные endpoint'ы для внутренних нужд
- Endpoint'ы с префиксом `/internal/` не следуют стандарту deprecation.
- Обязательны документация и owner.
- Удаляются по требованию.

## Инструменты

### OpenAPI Diff
```bash
# Установка oasdiff
pip install oasdiff

# Проверка на breaking changes
oasdiff breaking old-openapi.json new-openapi.json

# Проверка в CI
oasdiff breaking baseline/openapi.json docs/openapi.json --fail-on-detected
```

### Автоматизация в CI
- Pre-commit: проверка breaking changes на локальной машине
- CI pipeline: блокировка PR с breaking changes
- Release gate: окончательная проверка перед релизом

## Ответственность

- **Backend разработчик**: Создает migration guide, помечает endpoints
- **Tech lead**: Утверждает breaking changes, сокращение deprecation-окна
- **QA**: Проверяет backward compatibility, тестирует старый endpoint
- **DevOps**: Настраивает oasdiff в CI/CD
- **Product owner**: Утверждает даты sunset для production endpoints

## Связанные документы

- [API Contract Policy](./API_CONTRACT_POLICY.md) - политике OpenAPI как SSOT
- [Architecture Boundaries](./ARCHITECTURE_BOUNDARIES.md) - границы слоев API/Service/Repository
- [OpenAPI Documentation](http://localhost:8000/docs) - интерактивная документация
