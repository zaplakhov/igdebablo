# Интеграция с Wildberries API

Этот модуль реализует анти-коррупционный слой (Anti-Corruption Layer) для интеграции с Wildberries API.

## Архитектура

### Компоненты

1. **WildberriesAdapter** (`adapter.py`)
   - Единая точка доступа к WB API
   - Централизованный retry/backoff/rate-limit
   - Observability (логи, метрики)
   - Автоматическое маппинг данных в доменную модель

2. **WBDataMapper** (`mapper.py`)
   - Маппинг сырых данных из WB API в структурированный формат
   - Преобразование в доменную модель приложения

3. **WBBatchMapper** (`batch_mapper.py`)
   - Пакетная обработка данных
   - Обработка ошибок и логирование

4. **WBOperationMapper** (`operation_mapper.py`)
   - Классификация операций в соответствии с `docs/WB_CLASSIFICATION.md`
   - 19 типов операций (sale, return, logistics_delivery, etc.)

5. **Типы данных** (`types.py`)
   - `WBSalesOperation`: сырые данные из WB API
   - `WBDomainOperation`: доменная модель приложения
   - `WBAdapterConfig`: конфигурация адаптера

6. **Исключения** (`exceptions.py`)
   - `WBAPIClientError`: ошибка при вызове API
   - `WBDataMappingError`: ошибка при маппинге данных
   - `WBRateLimitError`: превышение rate limit

## Использование

### Простой пример

```python
from app.integrations.wildberries import WildberriesAdapter

async with WildberriesAdapter(api_key) as adapter:
    # Получение продаж с автоматическим маппингом в доменную модель
    operations = await adapter.get_sales(date_from, date_to)
    for op in operations:
        print(f"{op.operation_type}: {op.price} руб")
```

### Получение сырых данных

```python
async with WildberriesAdapter(api_key) as adapter:
    # Получение сырых данных (для отладки)
    raw_sales = await adapter.get_raw_sales(date_from, date_to)
    for sale in raw_sales:
        print(sale)
```

### Пакетная обработка с себестоимостью

```python
from app.integrations.wildberries import WildberriesAdapter
from app.integrations.wildberries.batch_mapper import WBBatchMapper

async with WildberriesAdapter(api_key) as adapter:
    # Получение сырых данных
    raw_sales = await adapter.get_raw_sales(date_from, date_to)

    # Словарь себестоимостей {sku: cost_price}
    cost_prices = {
        "SKU123": 500.0,
        "SKU456": 750.0,
    }

    # Пакетная обработка с себестоимостью
    domain_ops = WBBatchMapper.batch_to_domain(raw_sales, cost_prices)
    for op in domain_ops:
        print(f"{op.sku}: цена={op.price}, прибыль={op.profit}")
```

## API методы

### WildberriesAdapter

- `get_sales(date_from, date_to, map_to_domain=True)` - получение продаж
- `get_raw_sales(date_from, date_to)` - получение сырых данных
- `get_orders(date_from, date_to, flag=0)` - получение заказов
- `get_payments(date_from, date_to)` - получение начислений
- `get_stocks(warehouse_id=None)` - получение остатков
- `get_advertising_balance()` - получение баланса рекламного счета
- `get_advertising_campaigns()` - получение списка кампаний
- `get_advertising_stats(campaign_ids, date_from, date_to)` - получение статистики
- `ping()` - проверка подключения к API

## Маппинг данных

### WB Sales Payload → WBSalesOperation

```python
from app.integrations.wildberries.mapper import WBDataMapper

raw_data = {
    "nm_id": "123456",
    "supplier_article": "SKU123",
    "rr_dt": "2025-01-15T10:30:00",
    "quantity": 2,
    "retail_amount": 2000,
    "ppvz_for_pay": 1500,
    "delivery_rub": 100,
    "storage_fee": 50,
    "penalty": 0,
    # ... остальные поля
}

sales_op = WBDataMapper.map_sales_operation(raw_data)
```

### WBSalesOperation → WBDomainOperation

```python
from app.integrations.wildberries.mapper import WBDataMapper
from decimal import Decimal

# Преобразование в доменную модель
domain_op = WBDataMapper.to_domain(sales_op, cost_price=Decimal("800"))

print(f"Тип операции: {domain_op.operation_type}")
print(f"Прибыль: {domain_op.profit}")
print(f"ROI: {domain_op.roi}%")
```

## Классификация операций

Классификация операций автоматически выполняется при преобразовании в доменную модель:

```python
from app.integrations.wildberries.operation_mapper import WBOperationMapper

# Получение всех типов операций
types = WBOperationMapper.get_all_operation_types()
# ['sale', 'return', 'logistics_delivery', 'logistics_return', ...]

# Проверка валидности типа операции
is_valid = WBOperationMapper.is_operation_type_valid("sale")
# True

# Классификация операции
operation_type = WBOperationMapper.classify({
    "payment_reason": "Продажа",
    "document_type": "Продажа",
    "quantity": 1,
    "price": 1000,
    "return_quantity": 0,
})
# "sale"
```

## Observability

### Метрики

```python
async with WildberriesAdapter(api_key) as adapter:
    await adapter.get_sales(date_from, date_to)

    # Получение метрик
    metrics = adapter.metrics
    print(f"Всего запросов: {metrics['requests_total']}")
    print(f"Успешных: {metrics['requests_success']}")
    print(f"Неудачных: {metrics['requests_failed']}")
```

### Логирование

Все операции адаптера логируются на уровне INFO:

```
WB Adapter: Получение продаж за период 2025-01-01 - 2025-01-31
WB Adapter: Получено 1500 сырых записей
WB Adapter: Сопоставлено 1500 доменных операций
```

## Обработка ошибок

### Обработка исключений

```python
from app.integrations.wildberries import WildberriesAdapter
from app.integrations.wildberries.exceptions import (
    WBAPIClientError,
    WBRateLimitError,
)

try:
    async with WildberriesAdapter(api_key) as adapter:
        operations = await adapter.get_sales(date_from, date_to)
except WBRateLimitError as e:
    # Превышен rate limit - подождите и повторите
    print(f"Rate limit exceeded. Retry after: {e.retry_after} seconds")
except WBAPIClientError as e:
    # Ошибка API
    print(f"API error: {e.message}")
    if e.status_code:
        print(f"Status code: {e.status_code}")
```

## Конфигурация

```python
from app.integrations.wildberries import WildberriesAdapter, WBAdapterConfig

config = WBAdapterConfig(
    max_retries=5,
    base_delay=2.0,
    max_delay=60.0,
    enable_rate_limiting=True,
    requests_per_minute=60,
    enable_metrics=True,
)

async with WildberriesAdapter(api_key, config) as adapter:
    operations = await adapter.get_sales(date_from, date_to)
```

## Backward Compatibility

Для обратной совместимости с существующим кодом используйте `get_raw_sales()`:

```python
# Старый код
async with WildberriesClient(api_key) as client:
    sales = await client.get_sales(date_from, date_to)

# Новый код (совместимый)
async with WildberriesAdapter(api_key) as adapter:
    sales = await adapter.get_raw_sales(date_from, date_to)
```

## Консистентность классификации

Классификация операций остается консистентной с `docs/WB_CLASSIFICATION.md`:

- Все 19 типов операций поддерживаются
- Используется существующая логика из `app/utils/wb_parser.py`
- Автоматическая классификация при маппинге в доменную модель

## Thread Safety

`WildberriesAdapter` является thread-safe:

- Каждый экземпляр имеет свой контекст
- Использует `asynccontextmanager` для управления жизненным циклом
- Методы `_record_request()` безопасны для конкурентного доступа

## Требования

- Python 3.8+
- httpx
- tenacity (для retry)

## Документация

- `docs/WB_CLASSIFICATION.md` - спецификация типов операций
- `docs/WB_API.md` - документация Wildberries API (если есть)

## Планы развития

- [ ] Добавить кэширование результатов запросов
- [ ] Реализовать rate limiting на уровне адаптера
- [ ] Добавить поддержку метрик (Prometheus)
- [ ] Улучшить observability (трейсинг)
- [ ] Добавить интеграционные тесты
