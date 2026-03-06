# Feature Flags System

Обзор системы feature flags для постепенного rollout новой архитектуры.

## Назначение

Feature flags позволяют постепенно внедрять новые архитектурные решения с возможностью мгновенного rollback без redeploy.

## Доступные Feature Flags

### 1. `wb_adapter_v2`
**Описание:** Новый WildberriesAdapter с retry/backoff/rate-limit и анти-коррупционным слоем.

**Rollout Phases:**
- Dark (0%): Старый код используется полностью
- Whitelist: Только для test users
- 10%: 10% пользователей получают новый адаптер
- 50%: 50% пользователей получают новый адаптер
- 100%: Все пользователи используют новый адаптер

**Cleanup:** После стабильной работы на 100% удалить старый `wb.py` код.

---

### 2. `sync_idempotent_v2`
**Описание:** Идемпотентность sync-задач и distributed lock для безопасных retry.

**Rollout Phases:**
- Dark (0%): Старый sync без idempotency и lock
- Whitelist: Только для test accounts
- 10%: 10% sync задач используют idempotency + lock
- 50%: 50% sync задач используют idempotency + lock
- 100%: Все sync задачи используют idempotency + lock

**Metrics:**
- `duplicates_count`: Количество обнаруженных дублей
- `lock_contentions_count`: Количество конфликтов блокировок
- `retry_success_rate`: Процент успешных retry

**Cleanup:** После стабильной работы на 100% удалить legacy sync path.

---

### 3. `endpoint_service_v2`
**Описание:** Новые endpoint с сервисным слоем (transport orchestration).

**Rollout Phases:**
- Dark (0%): Старые endpoint без сервиса
- Whitelist: Только для test users
- 10%: 10% запросов используют новые endpoint
- 50%: 50% запросов используют новые endpoint
- 100%: Все запросы используют новые endpoint

**Cleanup:** После стабильной работы на 100% удалить старые endpoint.

---

## Использование

### Backend

#### Проверка флага

```python
from app.features import (
    FeatureFlagName,
    is_enabled,
    record_flag_check,
    record_flag_usage,
)

# Проверка флага для пользователя
user_id = 123
flag_enabled = is_enabled(FeatureFlagName.WB_ADAPTER_V2, user_id)

# Запись метрики проверки
record_flag_check(
    flag_name=FeatureFlagName.WB_ADAPTER_V2,
    user_identifier=user_id,
    is_enabled=flag_enabled,
    rollout_percentage=get_rollout_percentage(FeatureFlagName.WB_ADAPTER_V2),
)

if flag_enabled:
    # Новый путь
    result = wb_adapter_v2.fetch_data(token, params)
    record_flag_usage(
        flag_name=FeatureFlagName.WB_ADAPTER_V2,
        user_identifier=user_id,
        execution_path="new",
        success=True,
    )
else:
    # Старый путь
    result = wb_legacy.fetch_data(token, params)
    record_flag_usage(
        flag_name=FeatureFlagName.WB_ADAPTER_V2,
        user_identifier=user_id,
        execution_path="legacy",
        success=True,
    )
```

#### Запись метрик

```python
from app.features import FeatureFlagMetrics

# Запись rollback
record_rollback_event(
    flag_name=FeatureFlagName.WB_ADAPTER_V2,
    reason="High error rate on new path",
    user_identifier=user_id,
    error_details=str(e),
)

# Запись обнаружения дубликата
record_duplicate_detected(
    operation_id=operation_id,
    user_id=user_id,
    flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
)

# Запись lock contention
record_lock_contention(
    lock_key=lock_key,
    user_id=user_id,
    flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
)

# Запись успешного retry
record_retry_success(
    operation_id=operation_id,
    user_id=user_id,
    attempt=2,
    flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
)
```

---

## Конфигурация через переменные окружения

Feature flags настраиваются через `.env` файл:

```bash
# WB Adapter V2
WB_ADAPTER_V2_ROLLOUT_PERCENT=0
WB_ADAPTER_V2_WHITELIST="user1@example.com,user2@example.com"
WB_ADAPTER_V2_FORCE_ENABLE=false

# Sync Idempotent V2
SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT=0
SYNC_IDEMPOTENT_V2_WHITELIST="123,456"
SYNC_IDEMPOTENT_V2_FORCE_ENABLE=false

# Endpoint Service V2
ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT=0
ENDPOINT_SERVICE_V2_WHITELIST="admin@example.com"
ENDPOINT_SERVICE_V2_FORCE_ENABLE=false
```

**Приоритет проверки:**
1. `FORCE_ENABLE` (если true, включен для всех)
2. Whitelist (если пользователь в списке)
3. Rollout Percentage (детерминированный хеш от user_id)

---

## Rollout Playbook

### Phase 1: Dark (0%)
**Цель:** Убедиться, что старый код работает стабильно.

**Действия:**
1. Убедиться, что rollout percentage = 0
2. Собрать baseline метрики (error rate, latency, throughput)
3. Проверить алерты и мониторинг
4. Длительность: 1-2 дня

**Критерий перехода:** Стабильная работа старого пути.

---

### Phase 2: Whitelist
**Цель:** Тестирование нового пути на ограниченном наборе пользователей.

**Действия:**
1. Добавить test users в whitelist через env
2. Rollout percentage = 0
3. Мониторить логи новых путей
4. Проверить идемпотентность и lock
5. Собрать feedback от команды
6. Длительность: 1-2 дня

**Критерий перехода:** Новый путь работает стабильно для whitelist users.

---

### Phase 3: 10%
**Цель:** Начало постепенного rollout на прод-трафик.

**Действия:**
1. Установить `ROLLOUT_PERCENT=10`
2. Мониторить метрики ошибок, дубли, lock contention
3. Проверить retry success rate
4. Быстро откатиться если error rate > baseline + 5%
5. Длительность: 1 день

**Критерий перехода:** Error rate < baseline + 2%, дубли < 1%, lock contention < 5/min.

---

### Phase 4: 50%
**Цель:** Расширение rollout до половины трафика.

**Действия:**
1. Установить `ROLLOUT_PERCENT=50`
2. Мониторить нагрузку и производительность
3. Проверить отсутствие регрессий
4. Готовить план cleanup legacy path
5. Длительность: 1-2 дня

**Критерий перехода:** Стабильная работа на 50% трафика.

---

### Phase 5: 100%
**Цель:** Полный rollout на весь трафик.

**Действия:**
1. Установить `ROLLOUT_PERCENT=100`
2. Мониторить стабильность на полном трафике
3. Выполнить cleanup legacy path после 1-2 недель стабильной работы
4. Обновить документацию
5. Длительность мониторинга: 1-2 недели

**Критерий перехода:** Стабильная работа на 100% трафика в течение 1-2 недель.

---

## Rollback Playbook

### Trigger Conditions

Мгновенный rollback требуется если:
- Error rate > baseline + 5% на новом пути
- Много duplicate detections (> 10% от sync операций)
- High lock contention (> 50 wait events/min)
- User complaints или regressions
- Retry success rate < 80%

### Rollback Actions

1. **Мгновенный rollback:**
   ```bash
   WB_ADAPTER_V2_ROLLOUT_PERCENT=0
   # или удалить whitelist пользователей
   ```

2. **Анализ root cause:**
   - Проверить логи и метрики
   - Найти конкретную причину проблем
   - Исправить проблему

3. **Повторный rollout:**
   - Начать с whitelist
   - Постепенно увеличивать процент
   - Мониторить метрики

---

## Observability

### Key Metrics

- `flag_checks_total`: Количество проверок флагов
- `flag_enabled_count`: Количество включенных проверок
- `flag_usage_new_path`: Использование нового пути
- `flag_usage_legacy_path`: Использование старого пути
- `flag_usage_success_rate`: Успешность выполнения
- `rollbacks_count`: Количество rollback событий
- `duplicates_count`: Количество дублей
- `lock_contentions_count`: Количество конфликтов блокировок
- `retries_success_count`: Успешные retry
- `retries_failed_count`: Неудачные retry
- `retry_success_rate`: Процент успешных retry

### API для метрик

```bash
# Получить метрики всех флагов за 24 часа
GET /api/admin/features/metrics

# Получить метрики конкретного флага
GET /api/admin/features/metrics?flag_name=wb_adapter_v2&hours=24

# Получить playbook rollout
GET /api/admin/features/rollout/playbook

# Проверить состояние флагов
GET /api/admin/features/flags

# Проверить флаг для конкретного пользователя
GET /api/admin/features/flags/wb_adapter_v2/check?user_id=123
```

### Alerting

Настроить алерты на:
- Rollback events (any rollback = critical)
- Duplicates > 10% от sync операций (warning)
- Lock contention > 50/min (warning)
- Retry success rate < 80% (warning)

---

## Cleanup Legacy Path

После стабильной работы на 100% трафика в течение 1-2 недель:

1. Удалить legacy код:
   - Удалить старые endpoint
   - Удалить старые sync функции
   - Удалить старые wrapper функции

2. Обновить документацию:
   - Обновить README
   - Обновить API docs
   - Обновить ARCHITECTURE.md

3. Удалить feature flag:
   - Можно оставить флаг для будущего использования (force disable)
   - Или удалить полностью (если cleanup выполнен)

---

## Best Practices

1. **Всегда записывайте метрики** при проверке и использовании флагов.
2. **Мониторируйте метрики** постоянно, особенно при rollout.
3. **Готовьтесь к rollback** в любой момент.
4. **Тестируйте на whitelist users** перед rollout на прод.
5. **Используйте детерминированный хеш** для консистентного поведения.
6. **Не удаляйте legacy код** сразу после 100%, дайте 1-2 недели.
7. **Документируйте проблемы** при rollback для улучшения.

---

## Пример интеграции в сервис

```python
from app.features import FeatureFlagName, is_enabled, record_flag_check, record_flag_usage

class WBSyncService:
    def sync_wb_data(self, user_id: int, account_id: int):
        flag_enabled = is_enabled(FeatureFlagName.SYNC_IDEMPOTENT_V2, user_id)
        record_flag_check(
            flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
            user_identifier=user_id,
            is_enabled=flag_enabled,
            rollout_percentage=get_rollout_percentage(FeatureFlagName.SYNC_IDEMPOTENT_V2),
        )

        try:
            if flag_enabled:
                # Новый путь с idempotency и lock
                result = self._sync_with_idempotency(user_id, account_id)
                record_flag_usage(
                    flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
                    user_identifier=user_id,
                    execution_path="new",
                    success=True,
                )
            else:
                # Старый путь
                result = self._sync_legacy(user_id, account_id)
                record_flag_usage(
                    flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
                    user_identifier=user_id,
                    execution_path="legacy",
                    success=True,
                )
            return result
        except Exception as e:
            record_flag_usage(
                flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
                user_identifier=user_id,
                execution_path="new" if flag_enabled else "legacy",
                success=False,
                error_message=str(e),
            )
            raise
```

---

## Дополнительные ресурсы

- API Docs: `/docs` (Swagger UI)
- Admin API: `/api/admin/features/*` (admin only)
- Rollout Playbook: `/api/admin/features/rollout/playbook`
