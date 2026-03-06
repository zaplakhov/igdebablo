# Отчет по безопасности и проверке кода

Дата проверки: 2025-01-27

## ✅ Положительные моменты

### 1. SQL Injection защита
- ✅ Все запросы используют SQLAlchemy ORM с параметризованными запросами
- ✅ Нет прямых SQL запросов с конкатенацией строк
- ✅ Использование `.filter()` с параметрами защищает от SQL injection

### 2. Аутентификация и авторизация
- ✅ JWT токены используются для аутентификации
- ✅ Все защищенные endpoints используют `get_current_active_user` или `get_current_admin_user`
- ✅ Проверка прав доступа на уровне зависимостей FastAPI
- ✅ Валидация `user_id` через `current_user.id` предотвращает доступ к чужим данным

### 3. Валидация входных данных
- ✅ Использование Pydantic схем для валидации
- ✅ Валидация размера файлов (макс. 10MB)
- ✅ Валидация количества строк в CSV (макс. 10000)
- ✅ Проверка формата файлов (только CSV)
- ✅ Валидация email, паролей, налогового учета

### 4. Rate Limiting
- ✅ Интегрирован `slowapi` для rate limiting
- ✅ Middleware настроен в `main.py`
- ⚠️ Rate limiting не применен к `/register` и `/login` endpoints (исправлено)

### 5. Логирование и мониторинг
- ✅ Структурированное логирование с `structlog`
- ✅ Интеграция Sentry для отслеживания ошибок
- ✅ Логирование ошибок без раскрытия чувствительной информации

### 6. CORS настройки
- ✅ CORS настроен с ограниченным списком origins
- ✅ Credentials включены только для разрешенных origins

### 7. Безопасность Redis кэша
- ✅ Ключи кэша создаются безопасно через `_make_cache_key()`
- ✅ Хэширование длинных ключей для предотвращения переполнения
- ⚠️ Использование `keys()` может быть медленным на больших БД (исправлено на SCAN)

## ⚠️ Найденные проблемы и исправления

### 1. Rate Limiting не применен к критичным endpoints
**Проблема:** В `backend/app/api/auth.py` есть комментарий о том, что rate limiting обрабатывается через middleware, но декораторы не применены к `/register` и `/login`.

**Исправление:** Добавлены декораторы `@limiter.limit("5/minute")` для `/register` и `@limiter.limit("10/minute")` для `/login`.

**Статус:** ✅ Исправлено

### 2. Redis keys() команда может быть медленной
**Проблема:** В `backend/app/utils/cache.py` функция `delete_cached()` использует `client.keys()`, которая блокирует Redis на больших базах данных.

**Исправление:** Заменено на использование `SCAN` для итеративного поиска ключей.

**Статус:** ✅ Исправлено

### 3. XSS через localStorage (известная проблема)
**Проблема:** JWT токены хранятся в `localStorage`, что делает их уязвимыми для XSS атак.

**Рекомендация:** Рассмотреть использование httpOnly cookies для хранения токенов (требует настройки CORS).

**Статус:** ⚠️ Известная проблема, требует архитектурных изменений

### 4. dangerouslySetInnerHTML используется безопасно
**Проверка:** В `src/components/ui/chart.tsx` используется `dangerouslySetInnerHTML`, но только для CSS стилей, не для пользовательского контента.

**Статус:** ✅ Безопасно

### 5. Дефолтный JWT_SECRET в конфигурации
**Проблема:** В `backend/app/config.py` есть дефолтное значение `JWT_SECRET = "your-secret-key-change-in-production"`.

**Рекомендация:** Убедиться, что в production используется переменная окружения с сильным секретом.

**Статус:** ⚠️ Требует проверки в production

## 🔒 Рекомендации по улучшению безопасности

### Высокий приоритет
1. **Применить rate limiting к критичным endpoints** - ✅ Выполнено
2. **Оптимизировать Redis операции** - ✅ Выполнено
3. **Проверить JWT_SECRET в production** - ⚠️ Требует ручной проверки

### Средний приоритет
1. **Рассмотреть переход на httpOnly cookies** для токенов
2. **Добавить CSRF защиту** для state-changing операций
3. **Добавить валидацию длины пароля** (минимум 8 символов, сложность)

### Низкий приоритет
1. **Добавить security headers** (X-Content-Type-Options, X-Frame-Options, etc.)
2. **Регулярное обновление зависимостей** для исправления уязвимостей
3. **Добавить rate limiting на уровне IP** для защиты от DDoS

## 📊 Итоговая оценка безопасности

**Общая оценка:** 🟢 Хорошо

- ✅ SQL Injection: Защищено
- ✅ Аутентификация: Защищено
- ✅ Авторизация: Защищено
- ✅ Валидация данных: Защищено
- ⚠️ Rate Limiting: Частично (исправлено)
- ⚠️ XSS: Известная проблема с localStorage
- ✅ Логирование: Настроено
- ✅ Мониторинг: Настроено

## npm Dependency Audit Triage Process

### Severity Policy
- **Critical**: Всегда блокирует CI, требуется немедленное исправление
- **High**: Блокирует CI по умолчанию, allowlist возможен с documented owner/ETA
- **Moderate**: Только предупреждение, не блокирует CI
- **Low**: Не блокирует и не предупреждает

### Allowlist Management

CVE добавленные в allowlist ОБЯЗАТЕЛЬНО включают:
1. **Owner/Team**: Ответственный за исправление (например, `@team-ai`, `@team-frontend`)
2. **ETA**: Планируемая дата исправления (формат `YYYY-MM-DD`)
3. **Mitigation Strategy**: Меры снижения риска до исправления
4. **Rationale**: Обоснование, почему обновление невозможно применить немедленно (например, breaking change, зависимость от внешнего ecosystem)

**Процесс добавления CVE в allowlist:**
1. Выполнить `npm audit --json` для получения полного списка уязвимостей
2. Определить, является ли CVE транзитивной зависимостью через major upgrade
3. Создать issue для backlog с описанием mitigations и ETA
4. Добавить CVE в `.audit-ci.jsonc` в формате `"GHSA-XXXX-XXXX-XXXX|package_name"` (только advisory ID для audit-ci)
5. Обновить таблицу в `docs/SECURITY_AUDIT.md` со всеми обязательными полями (owner, ETA, mitigation, rationale)
6. Получить approval от security lead или tech lead

### Weekly Review

Каждую неделю проводится review allowlist:
- Review всех элементов allowlist
- Удалить элементы, если ETA истекло или fix доступен
- Обновить ETA для ongoing items
- Создать issue для CVE с близким ETA
- Документировать progress в backlog

### Audit CI Workflow

1. `npx audit-ci --config .audit-ci.jsonc` запускается в CI jobs:
   - `.github/workflows/ci-quality-gates.yml` - Security Audit job
   - `.github/workflows/security-baseline.yml` - Dependency audit step

2. Логика выполнения:
   - Fail на high/critical vulnerabilities не в allowlist
   - Generate summary report с allowlisted items
   - Show-not-found: true для отображения всех checked advisories

3. Локальное воспроизведение:
   ```bash
   npm run security:audit-ci
   ```

### Текущий Allowlist Status

| Advisory ID | Package | Owner | ETA | Rationale & Mitigation |
|-------------|---------|-------|-----|------------------------|
| GHSA-345p-7cg4-v4c7 | @modelcontextprotocol/sdk | @team-ai | 2026-08-01 | Transitive via genkit ecosystem. Requires major Genkit upgrade. Mitigation: Network isolation, rate limiting, input validation |
| GHSA-43fc-jf86-j433 | axios | @team-ai | 2026-06-01 | Transitive in genkit/firebase-admin chain. Needs staged migration. Mitigation: Backend proxy, CORS restrictions, timeout limits |
| GHSA-43p4-m455-4f4j | @trpc/server | @team-ai | 2026-07-01 | High severity in genkit ecosystem. Requires coordinated major upgrade. Mitigation: JWT auth, rate limiting, Zod validation |
| GHSA-8r9q-7v3j-jr4g | @modelcontextprotocol/sdk | @team-ai | 2026-08-01 | Additional high in genkit MCP SDK. Part of transitive chain. Mitigation: Network isolation, rate limiting |
| GHSA-w48q-cv73-mx4w | @modelcontextprotocol/sdk | @team-ai | 2026-08-01 | Additional high in genkit MCP SDK. Part of transitive chain. Mitigation: Network isolation, rate limiting |

---

## Заключение

Код имеет хорошую базовую защиту от основных уязвимостей. Найденные проблемы были исправлены. Основные рекомендации касаются улучшения архитектуры безопасности (httpOnly cookies) и дополнительных мер защиты (CSRF, security headers).

