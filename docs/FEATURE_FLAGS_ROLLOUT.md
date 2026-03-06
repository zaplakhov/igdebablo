# Feature Flags Rollout Playbook - TECH-005

Документация по постепенному rollout новой архитектуры через feature flags.

## Обзор

В рамках TECH-005 были внедрены feature flags для постепенного rollout новой архитектуры с возможностью мгновенного rollback.

## Feature Flags

### 1. WB_ADAPTER_V2
**Название:** `wb_adapter_v2`

**Описание:** Новый WildberriesAdapter с retry/backoff/rate-limit и анти-коррупционным слоем.

**Архитектура:**
- Единая точка входа для всех WB API вызовов
- Автоматический retry с экспоненциальным backoff
- Rate limiting для предотвращения перегрузок
- Mapper слой для трансформации WB payload в доменную модель
- Классификация операций (19 типов) централизована

**Локация:**
- Backend: `backend/app/integrations/wildberries_adapter.py`
- Metrics: `backend/app/features/metrics.py`

**Переменные окружения:**
```bash
WB_ADAPTER_V2_ROLLOUT_PERCENT=0
WB_ADAPTER_V2_WHITELIST="user1@example.com,user2@example.com"
WB_ADAPTER_V2_FORCE_ENABLE=false
```

---

### 2. SYNC_IDEMPOTENT_V2
**Название:** `sync_idempotent_v2`

**Описание:** Идемпотентность sync-задач и distributed lock для безопасных retry.

**Архитектура:**
- Idempotency Key для детерминированной идентификации операций
- Idempotency Store для сохранения результатов операций
- Distributed Lock с Redis для координации конкурентных запусков
- UPSERT операции для предотвращения дублей

**Локация:**
- Backend: `backend/app/services/idempotency_store.py`, `backend/app/services/distributed_lock.py`
- Metrics: `backend/app/features/metrics.py`

**Переменные окружения:**
```bash
SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT=0
SYNC_IDEMPOTENT_V2_WHITELIST="123,456"
SYNC_IDEMPOTENT_V2_FORCE_ENABLE=false
```

---

### 3. ENDPOINT_SERVICE_V2
**Название:** `endpoint_service_v2`

**Описание:** Новые endpoint с сервисным слоем (transport orchestration).

**Архитектура:**
- Endpoint содержат только transport orchestration
- Бизнес-логика централизована в сервисном слое
- Дублирование логики устранено через переиспользуемые сервисы

**Локация:**
- Backend: `backend/app/services/` (новые сервисы)
- Endpoint: `backend/app/api/` (обновленные endpoint)

**Переменные окружения:**
```bash
ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT=0
ENDPOINT_SERVICE_V2_WHITELIST="admin@example.com"
ENDPOINT_SERVICE_V2_FORCE_ENABLE=false
```

---

## Rollout Strategy

### Phase 0: Dark Mode (0%)
**Цель:** Убедиться, что старый код работает стабильно.

**Действия:**
1. Убедиться, что все `ROLLBACK_PERCENT=0`
2. Собрать baseline метрики (error rate, latency, throughput)
3. Проверить алерты и мониторинг
4. Длительность: 1-2 дня

**Критерий перехода:** Стабильная работа старого пути.

---

### Phase 1: Whitelist (0%)
**Цель:** Тестирование нового пути на ограниченном наборе пользователей.

**Действия:**
1. Добавить test users/accounts в whitelist через env
2. `ROLLBACK_PERCENT=0` (остается 0)
3. Мониторить логи новых путей
4. Проверить идемпотентность и lock (для SYNC_IDEMPOTENT_V2)
5. Собрать feedback от команды
6. Длительность: 1-2 дня

**Критерий перехода:** Новый путь работает стабильно для whitelist users.

**Пример:**
```bash
WB_ADAPTER_V2_WHITELIST="test@igdebablo.com,admin@igdebablo.com"
SYNC_IDEMPOTENT_V2_WHITELIST="123,456"  # user IDs
```

---

### Phase 2: 10% Rollout
**Цель:** Начало постепенного rollout на прод-трафик.

**Действия:**
1. Установить `ROLLBACK_PERCENT=10`
2. Мониторить метрики ошибок, дубли, lock contention
3. Проверить retry success rate
4. Быстро откатиться если error rate > baseline + 5%
5. Длительность: 1 день

**Критерий перехода:**
- Error rate < baseline + 2%
- Дубли < 1%
- Lock contention < 5/min
- Retry success rate > 90%

**Пример:**
```bash
WB_ADAPTER_V2_ROLLOUT_PERCENT=10
SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT=10
ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT=10
```

---

### Phase 3: 50% Rollout
**Цель:** Расширение rollout до половины трафика.

**Действия:**
1. Установить `ROLLBACK_PERCENT=50`
2. Мониторить нагрузку и производительность
3. Проверить отсутствие регрессий
4. Готовить план cleanup legacy path
5. Длительность: 1-2 дня

**Критерий перехода:** Стабильная работа на 50% трафика.

**Пример:**
```bash
WB_ADAPTER_V2_ROLLOUT_PERCENT=50
SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT=50
ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT=50
```

---

### Phase 4: 100% Rollout
**Цель:** Полный rollout на весь трафик.

**Действия:**
1. Установить `ROLLBACK_PERCENT=100`
2. Мониторить стабильность на полном трафике
3. Выполнить cleanup legacy path после 1-2 недель стабильной работы
4. Обновить документацию
5. Длительность мониторинга: 1-2 недели

**Критерий перехода:** Стабильная работа на 100% трафика в течение 1-2 недель.

**Пример:**
```bash
WB_ADAPTER_V2_ROLLOUT_PERCENT=100
SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT=100
ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT=100
```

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
   # Через .env или Docker Compose
   WB_ADAPTER_V2_ROLLOUT_PERCENT=0
   SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT=0
   ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT=0

   # Или удалить whitelist
   WB_ADAPTER_V2_WHITELIST=""
   SYNC_IDEMPOTENT_V2_WHITELIST=""
   ENDPOINT_SERVICE_V2_WHITELIST=""
   ```

2. **Анализ root cause:**
   - Проверить логи: `tail -f backend/logs/app.log`
   - Получить метрики: `GET /api/admin/features/metrics`
   - Найти конкретную причину проблем
   - Исправить проблему

3. **Повторный rollout:**
   - Начать с whitelist
   - Постепенно увеличивать процент
   - Мониторить метрики

---

## Observability

### Key Metrics

Для каждого флага отслеживаются следующие метрики:

- `flag_checks_total`: Количество проверок флагов
- `flag_enabled_count`: Количество включенных проверок
- `flag_usage_new_path`: Использование нового пути
- `flag_usage_legacy_path`: Использование старого пути
- `flag_usage_success_rate`: Успешность выполнения
- `rollbacks_count`: Количество rollback событий
- `duplicates_count`: Количество дублей (SYNC_IDEMPOTENT_V2)
- `lock_contentions_count`: Количество конфликтов блокировок (SYNC_IDEMPOTENT_V2)
- `retries_success_count`: Успешные retry
- `retries_failed_count`: Неудачные retry
- `retry_success_rate`: Процент успешных retry

### API для метрик

```bash
# Получить метрики всех флагов за 24 часа
curl -H "Authorization: Bearer <token>" \
  http://localhost:8000/api/admin/features/metrics

# Получить метрики конкретного флага
curl -H "Authorization: Bearer <token>" \
  "http://localhost:8000/api/admin/features/metrics?flag_name=wb_adapter_v2&hours=24"

# Получить playbook rollout
curl -H "Authorization: Bearer <token>" \
  http://localhost:8000/api/admin/features/rollout/playbook

# Проверить состояние флагов
curl -H "Authorization: Bearer <token>" \
  http://localhost:8000/api/admin/features/flags

# Проверить флаг для конкретного пользователя
curl -H "Authorization: Bearer <token>" \
  "http://localhost:8000/api/admin/features/flags/wb_adapter_v2/check?user_id=123"
```

### Alerting

Настроить алерты на:

1. **Critical:**
   - Rollback events (any rollback = critical)

2. **Warning:**
   - Duplicates > 10% от sync операций
   - Lock contention > 50/min
   - Retry success rate < 80%

3. **Info:**
   - Feature flag state changes (rollout percentage change)

---

## Cleanup Legacy Path

После стабильной работы на 100% трафика в течение 1-2 недель:

### 1. WB_ADAPTER_V2 Cleanup

Удалить legacy код:
- `backend/app/services/wb.py` (legacy WB client)
- Обновить все сервисы для использования `WildberriesAdapter`

### 2. SYNC_IDEMPOTENT_V2 Cleanup

Удалить legacy код:
- Legacy sync функции в `backend/app/tasks/wb_sync.py`
- Удалить устаревшие wrapper функции

### 3. ENDPOINT_SERVICE_V2 Cleanup

Удалить legacy код:
- Устаревшие endpoint в `backend/app/api/`
- Обновить frontend для использования новых endpoint

### 4. Обновить документацию

- Обновить `README.md`
- Обновить `docs/ARCHITECTURE.md`
- Обновить `docs/DEPLOYMENT.md`
- Обновить API docs (`/docs` endpoint)

### 5. Удалить feature flag (опционально)

Можно оставить флаг для будущего использования (force disable):
```bash
WB_ADAPTER_V2_ROLLOUT_PERCENT=0
```

Или удалить полностью (если cleanup выполнен).

---

## Best Practices

1. **Всегда записывайте метрики** при проверке и использовании флагов.
2. **Мониторируйте метрики** постоянно, особенно при rollout.
3. **Готовьтесь к rollback** в любой момент.
4. **Тестируйте на whitelist users** перед rollout на прод.
5. **Используйте детерминированный хеш** для консистентного поведения.
6. **Не удаляйте legacy код** сразу после 100%, дайте 1-2 недели.
7. **Документируйте проблемы** при rollback для улучшения.
8. **Включайте логирование** для отладки на новых путях.
9. **Проверяйте idempotency** для критичных операций.
10. **Мониторите lock contention** для синхронных задач.

---

## Пример интеграции в сервис

### Backend Python

```python
from app.features import (
    FeatureFlagName,
    is_enabled,
    record_flag_check,
    record_flag_usage,
    get_rollout_percentage,
)

class WBSyncService:
    def sync_wb_data(self, user_id: int, account_id: int):
        flag_enabled = is_enabled(FeatureFlagName.SYNC_IDEMPOTENT_V2, user_id)
        record_flag_check(
            flag_name=FeatureFlagName.SYNC_IDEMPOTENT_V2,
            user_identifier=user_id,
            is_enabled=flag_enabled,
            rollout_percentage=get_rollout_percentage(
                FeatureFlagName.SYNC_IDEMPOTENT_V2
            ),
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

### Frontend TypeScript

```typescript
import { FeatureFlagName, executeWithFeatureFlag } from "@/lib/features";

const syncWBData = async (userId: number, accountId: number) => {
  return await executeWithFeatureFlag(
    FeatureFlagName.SYNC_IDEMPOTENT_V2,
    async () => {
      // Новый путь с idempotency и lock
      const response = await fetch(`/api/wb/sync/v2/${accountId}`, {
        method: "POST",
      });
      return response.json();
    },
    async () => {
      // Старый путь
      const response = await fetch(`/api/wb/sync/${accountId}`, {
        method: "POST",
      });
      return response.json();
    }
  );
};
```

---

## Дополнительные ресурсы

- API Docs: `http://localhost:8000/docs` (Swagger UI)
- Admin API: `http://localhost:8000/api/admin/features/*` (admin only)
- Rollout Playbook: `http://localhost:8000/api/admin/features/rollout/playbook`
- Backend Feature Flags: `backend/app/features/README.md`
- Frontend Feature Flags: `src/lib/features.ts`

---

## Timeline

| Phase | WB_ADAPTER_V2 | SYNC_IDEMPOTENT_V2 | ENDPOINT_SERVICE_V2 |
|-------|---------------|-------------------|---------------------|
| Dark Mode | - | - | - |
| Whitelist | 1-2 дня | 1-2 дня | 1-2 дня |
| 10% | 1 день | 1 день | 1 день |
| 50% | 1-2 дня | 1-2 дня | 1-2 дня |
| 100% | 1-2 недели | 1-2 недели | 1-2 недели |
| Cleanup | После 100% | После 100% | После 100% |

**Общий timeline:** ~3-4 недели на полный rollout всех флагов.
