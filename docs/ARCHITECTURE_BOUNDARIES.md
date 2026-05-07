# Architecture Boundaries

## Layering Policy

Проект следует трехслойной архитектуре: **API → Service → Repository → DB**

### API Layer
**Роль:** Роутинг, валидация входа/выхода, HTTP-коды, auth checks
**Ответственность:** 
- Прием HTTP запросов
- Валидация входных данных (через Pydantic модели)
- Аутентификация и авторизация
- Формирование HTTP ответов с правильными статус-кодами
- Ошибки API уровня (400, 401, 403, 404, etc.)

**Запрещено:**
- Прямой доступ к ORM/DB
- Бизнес-логика домена
- Прямые вызовы внешних сервисов

### Service Layer
**Роль:** Бизнес-правила, orchestration, транзакционные сценарии use-case уровня
**Ответственность:**
- Реализация бизнес-правил и логики домена
- Оркестрация операций между репозиториями
- Управление транзакциями
- Обработка исключений и трансформация бизнес-ошибок

**Правила:**
- Каждый метод соответствует одному use-case
- Транзакционные границы на уровне методов
- Использует Repository для доступа к данным

### Repository Layer
**Роль:** Чтение/запись, запросы к БД, отсутствие HTTP-логики
**Ответственность:**
- Инкапсуляция операций с БД
- Выполнение SQL запросов через ORM
- Маппинг данных из БД в модели

**Запрещено:**
- HTTP вызовы
- Бизнес-логика
- Зависимости от API слоя

### DB Layer
**Роль:** Хранение данных, целостность через constraints и foreign keys

## Allowed Dependencies

- ✅ API → Service
- ✅ Service → Repository
- ✅ Repository → DB/ORM
- ✅ Service → внешние сервисы (HTTP/мессенджеры)

## Forbidden Dependencies

- ❌ API → DB/ORM напрямую
- ❌ Repository → HTTP transport
- ❌ Repository → бизнес-логика
- ❌ API → доменные расчеты напрямую

## Exception Workflow

**Каждое исключение от архитектурных границ должно быть:**
1. Зафиксировано в виде Jira issue или GitHub issue
2. Иметь owner (ответственное лицо)
3. Иметь срок (deadline) для устранения
4. Иметь план погашения (refactoring plan)

**Шаблон для документирования исключения:**

```markdown
### Exception: [Краткое описание]

**Owner:** @username
**Deadline:** YYYY-MM-DD
**Plan:** План рефакторинга

**Причина:** Почему текущий код нарушает границы
**Риск:** Какое влияние это имеет на проект
```

## Implementation Status

**Состояние на 2026-03-03:**

✅ **Repository Seam введен:**
- Создан `backend/app/repositories/wb_repository.py`
- `WBRepository` используется в специализированных WB service-слоях, например `WBAccountsService`
- Прямые ORM запросы заменены на вызовы репозитория

✅ **Boundary Compliance:**
- `delete_wb_account` endpoint → использует `WBAccountsService.delete_account`
- API слой не содержит прямых ORM операций

🔄 **Следующие шаги:**
- Расширить `WBRepository` для всех сущностей
- Перенести все прямые ORM вызовы из API в Service/Repository
- Создать boundary тесты для всех endpoints
