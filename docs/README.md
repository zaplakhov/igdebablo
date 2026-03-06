# Документация проекта "И где бабло?"

## 📋 Оглавление

### Начало работы
- **[SETUP.md](SETUP.md)** — Полная инструкция по установке и настройке
- **[QUICK_START.md](QUICK_START.md)** — Быстрый старт за 5 минут
- **[DOCKER_QUICK_START.md](DOCKER_QUICK_START.md)** — Запуск через Docker

### Разработка
- **[DEVELOPMENT.md](DEVELOPMENT.md)** — Руководство разработчика
- **[TESTING.md](TESTING.md)** — Тестирование
- **[TESTING_WB.md](TESTING_WB.md)** — Тестирование WB интеграции

### Архитектура
- **[ARCHITECTURE.md](ARCHITECTURE.md)** — Архитектура системы
- **[WB_CLASSIFICATION.md](WB_CLASSIFICATION.md)** — Классификация операций Wildberries
- **[FEATURE_FLAGS_ROLLOUT.md](FEATURE_FLAGS_ROLLOUT.md)** — Rollout playbook для feature flags (TECH-005)

### Governance
- **[API_CONTRACT_POLICY.md](API_CONTRACT_POLICY.md)** — Политика каноничного API-контракта (OpenAPI SSOT)
- **[API_BREAKING_CHANGES_POLICY.md](API_BREAKING_CHANGES_POLICY.md)** — Политика breaking changes и deprecation
- **[API_CONTRACTS.md](API_CONTRACTS.md)** — Управление API контрактами (OpenAPI Diff)
- **[ARCHITECTURE_BOUNDARIES.md](ARCHITECTURE_BOUNDARIES.md)** — Границы слоев API/Service/Repository

### API
- **[api.md](api.md)** — REST API документация
- **[api-guide.md](api-guide.md)** — Руководство по API

### Развёртывание
- **[DOCKER.md](DOCKER.md)** — Docker развёртывание
- **[deployment.md](deployment.md)** — Production развёртывание
- **[DATABASE_RECREATE.md](DATABASE_RECREATE.md)** — Пересоздание БД

### Настройка сервисов
- **[ADMIN_SETUP.md](ADMIN_SETUP.md)** — Настройка администратора
- **[TELEGRAM_BOT_SETUP.md](TELEGRAM_BOT_SETUP.md)** — Telegram бот
- **[ENCRYPTION.md](ENCRYPTION.md)** — Шифрование данных
- **[SECURITY_AUDIT.md](SECURITY_AUDIT.md)** — Аудит безопасности

### Скрипты
- **[SCRIPTS.md](SCRIPTS.md)** — Описание скриптов управления

### Устранение проблем
- **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** — Решение типичных проблем
- **[FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md)** — Интеграция фронтенда

---

## 🏗️ Структура сервисов

```
MetricsService          — Расчёт KPI и unit-экономики
WBService               — Интеграция с Wildberries API
RateLimitManager        — Защита от rate-limiting
TokenValidator          — Валидация WB токенов
SyncLog                 — Журнал синхронизации
```

## 📊 Ключевые формулы

```
Revenue = SoldValue - ReturnsValue
Expenses = Cost + Commission + Logistics + Storage + Ads + Penalties
GrossProfit = Revenue - Expenses
ReturnsPercent = (ReturnsValue / Revenue) × 100%
```
