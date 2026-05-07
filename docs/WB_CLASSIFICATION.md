# Классификация операций Wildberries

## Обзор

Система автоматически классифицирует все операции, полученные из Wildberries API, в соответствии с типом операции (поле `payment_reason`). Классификация необходима для правильного учета финансов, расчета KPI и анализа данных.

## Типы операций

| Код типа операции | Название | Payment Reason | Описание |
|---|---|---|---|
| `sale` | Продажа | Продажа | Продажа товара покупателю |
| `return` | Возврат | Возврат | Возврат товара от покупателя |
| `logistics_delivery` | Логистика | Логистика | Стоимость доставки товара до покупателя |
| `logistics_return` | Логистика (возврат) | Логистика | Стоимость возврата товара от покупателя |
| `reimbursement` | Возмещение издержек | Возмещение издержек по перевозке/по складским операциям с товаром | Корректировка комиссий и логистики |
| `pvz_reimbursement` | Возмещение за ПВЗ | Возмещение за выдачу и возврат товаров на ПВЗ | Компенсация за выдачу на ПВЗ |
| `storage` | Хранение | Хранение | Плата за хранение товара на складе WB |
| `logistics_correction` | Коррекция логистики | Коррекция логистики | Корректировка стоимости логистики |
| `withholding` | Удержание | Удержание | Удержания из выплат продавцу |
| `penalty` | Штрафы | Штраф | Штрафы от WB |
| `acquiring_correction` | Корректировка эквайринга | Корректировка эквайринга | Корректировка платежной комиссии |
| `storage_recalc` | Пересчет хранения | Пересчет хранения | Перерасчет платы за хранение |
| `acceptance_recalc` | Пересчет платной приемки | Пересчет платной приемки | Перерасчет стоимости приемки |
| `logistics_reversal` | Сторно логистики | Сторно логистики | Отмена (сторно) логистики |
| `acceptance` | Платная приемка | Платная приемка | Стоимость приемки товара на склад |
| `damage_compensation` | Компенсация ущерба | Компенсация ущерба | Компенсация за поврежденный товар |
| `loyalty_discount_compensation` | Компенсация скидки лояльности | Компенсация скидки по программе лояльности | Компенсация скидок программы лояльности |
| `sales_correction` | Коррекция продаж | Коррекция продаж | Корректировка данных о продажах |
| `voluntary_return_compensation` | Добровольная компенсация при возврате | Добровольная компенсация при возврате | Компенсация при добровольном возврате |
| `payment_schedule_change` | Изменение срока перечисления | Разовое изменение срока перечисления денежных средств | Изменение даты выплаты |
| `other` | Другое | Любое другое значение | Резервный тип для неклассифицированных операций |

## Распределение типов операций

Типичное распределение операций по типам (по данным за 2024-2025):

| Тип операции | % записей |
|---|---|
| `reimbursement` | ~43.9% |
| `logistics_delivery` | ~23.1% |
| `sale` | ~17.9% |
| `pvz_reimbursement` | ~11.2% |
| `logistics_correction` | ~1.6% |
| `storage` | ~0.9% |
| `return` | ~0.4% |
| `acquiring_correction` | ~0.3% |
| `logistics_reversal` | ~0.2% |
| `withholding` | ~0.2% |
| `penalty` | ~0.1% |
| Прочие | ~0.1% |

## Учет в финансовых расчетах

### Выручка (Revenue)
Выручка = Сумма всех `sale` - Сумма всех `return`

### Расходы (Expenses)
Расходы включают:
- `logistics_delivery` - логистика (доставка)
- `storage` - хранение на складе
- `penalty` - штрафы
- `acquiring_correction` - эквайринг
- `withholding` - удержания
- `logistics_correction`, `logistics_reversal` - коррекции логистики
- `storage_recalc`, `acceptance_recalc` - перерасчеты
- `acceptance` - платная приемка

### Возмещения (Reimbursements)
Возмещения уменьшают расходы:
- `reimbursement` - возмещение издержек
- `pvz_reimbursement` - возмещение за ПВЗ
- `damage_compensation` - компенсация ущерба
- `loyalty_discount_compensation` - компенсация скидок
- `voluntary_return_compensation` - компенсация при возврате

## Поля классификации в БД

| Поле | Тип | Описание |
|---|---|---|
| `payment_reason` | VARCHAR | Обоснование для оплаты (из WB API) |
| `document_type` | VARCHAR | Тип документа (Продажа/Возврат) |
| `srid` | VARCHAR | Уникальный идентификатор транзакции |
| `return_quantity` | INTEGER | Количество возврата |
| `operation_type` | VARCHAR | Тип операции (классифицированный) |

## Логика классификации

Классификация выполняется в функции `classify_operation()` из `app/utils/wb_parser.py`:

```python
def classify_operation(sales_data: Dict) -> str:
    """
    Классификация типа операции на основе полей из WB API
    """
    payment_reason = sales_data.get("payment_reason", "")
    document_type = sales_data.get("document_type", "")
    
    if payment_reason == "Продажа" and document_type == "Продажа":
        return "sale"
    elif payment_reason == "Возврат" and document_type == "Возврат":
        return "return"
    # ... и так далее для всех типов
```

## Пересинхронизация данных

Если классификация была обновлена после загрузки данных, необходимо пересинхронизировать данные:

### Через API (админ)
```bash
curl -X POST "http://localhost:8000/api/wb/resync-period?date_from=2024-01-29&date_to=2025-12-25" \
  -H "Authorization: Bearer <admin_token>"
```

### Прямое удаление и перезагрузка
```sql
DELETE FROM sales_data;
UPDATE wb_accounts SET is_fully_synced = FALSE, last_sync_at = NULL;
```

```bash
# Запуск полной синхронизации
celery -A app.celery_app worker --loglevel=info &
celery -A app.celery_app beat --loglevel=info &
```

## Проверка классификации

### Проверка полноты классификации
```sql
SELECT 
    COUNT(*) as total,
    COUNT(CASE WHEN operation_type IS NOT NULL AND operation_type != '' THEN 1 END) as has_operation_type,
    COUNT(CASE WHEN operation_type = 'other' THEN 1 END) as other_count
FROM sales_data;
```

### Распределение по типам операций
```sql
SELECT operation_type, COUNT(*) as cnt 
FROM sales_data 
GROUP BY operation_type 
ORDER BY cnt DESC;
```

### Неклассифицированные операции
```sql
SELECT payment_reason, COUNT(*) as cnt 
FROM sales_data 
WHERE operation_type = 'other'
GROUP BY payment_reason 
ORDER BY cnt DESC;
```

## Источники данных

- **WB Finance API:** `POST /api/finance/v1/sales-reports/detailed`
  - Поле `docTypeName` → `document_type`
  - Поле `sellerOperName` → `payment_reason`
  - Поле `rrdId` → `wb_rrd_id`
  - Денежные поля (`retailAmount`, `forPay`, `deliveryService`, `paidStorage`, `deduction`, `penalty`, `additionalPayment`) используются для PnL и аудита сверки.

## Примечания

1. **Цель:** Классификация должна покрывать 100% записей (`operation_type != 'other'`)
2. **Обновление:** При появлении новых типов операций в WB API необходимо обновить функцию `classify_operation()`
3. **Тестирование:** После добавления нового типа операций необходимо:
   - Пересинхронизировать данные
   - Проверить распределение по типам
   - Убедиться, что нет записей с `operation_type = 'other'`
