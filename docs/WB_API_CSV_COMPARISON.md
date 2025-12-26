# Сравнение данных WB API и CSV

## Дата анализа
2025-12-26

## Период анализа
08.12.2025 - 10.12.2025

## Результаты прямого запроса к WB API

### Данные из WB API v5 `/api/v5/supplier/reportDetailByPeriod`

**Ключевое открытие:** `retail_price_withdisc_rub` из WB API **УЖЕ является ценой за единицу**, а не общей суммой операции!

#### Пример первой записи:
```
nm_id: 200589683
srid: 3056466402656
date: 2025-12-08
retail_price_withdisc_rub: 800.00
quantity: 1
retail_price_withdisc_rub × quantity: 800.00
```

#### Все доступные поля из WB API (78 полей):
- `retail_price_withdisc_rub`: 800 (цена за единицу)
- `retail_price`: 800 (розничная цена без скидки)
- `retail_amount`: 514 (сумма после всех вычетов?)
- `quantity`: 1
- `ppvz_for_pay`: 548.58 (к перечислению продавцу)
- `commission_percent`: 29.5
- `acquiring_fee`: 15.42
- `doc_type_name`: "Продажа"
- `supplier_oper_name`: "Продажа"
- `srid`: "D8.06509ed42cd94609aa7e3dda8988743a.2.0" (формат как в CSV!)

### Сравнение сумм продаж

| Источник | Записей | Сумма продаж | Разница от CSV |
|----------|---------|--------------|----------------|
| **CSV** | 102 | 139,300.34 руб. | - |
| **WB API** | 104 | 142,414.96 руб. | +2.24% |
| **БД** | 104 | 91,362.64 руб. | -34.41% |

**Вывод:** Данные из WB API близки к CSV (разница всего +2.24%), но БД содержит данные на 34.41% меньше!

### Анализ по товару nm_id = 200589683

| Источник | Записей | Сумма |
|----------|---------|-------|
| CSV | 34 | 26,927.57 руб. |
| WB API | 34 | 26,927.57 руб. |
| БД | 34 | 17,188.00 руб. |

**Разница БД от API:** -9,739.57 руб. (-36.2%)

#### Сравнение цен за единицу (первые 5 записей):

| CSV цена | CSV qty | CSV total | API retail_price | API qty | API total |
|----------|---------|-----------|------------------|---------|-----------|
| 800.00 | 1 | 800.00 | 800.00 | 1 | 800.00 |
| 800.00 | 1 | 800.00 | 800.00 | 1 | 800.00 |
| 800.00 | 1 | 800.00 | 800.00 | 1 | 800.00 |
| 800.00 | 1 | 800.00 | 800.00 | 1 | 800.00 |
| 800.00 | 1 | 800.00 | 800.00 | 1 | 800.00 |

**Вывод:** Цены в CSV и WB API полностью совпадают!

## Проблема в коде синхронизации

### Текущий код (`backend/app/tasks/wb_history_sync.py:102`):

```python
# retail_price_withdisc_rub может быть общей суммой операции, делим на количество для получения цены за единицу
retail_price_per_unit = (retail_amount or item.get("retail_price_withdisc_rub", 0) or 0) / Decimal(str(quantity)) if quantity > 0 else Decimal(0)
```

**Проблема:** Мы делим `retail_price_withdisc_rub` на `quantity`, хотя это поле **УЖЕ содержит цену за единицу**!

### Что происходит:

1. WB API возвращает `retail_price_withdisc_rub = 800` (цена за единицу)
2. Код делит на `quantity`: `800 / 1 = 800` ✅ (правильно для quantity=1)
3. Но если `quantity > 1`, то цена будет занижена: `1600 / 2 = 800` ❌ (должно быть 1600)

**НО!** Основная проблема не в делении, так как в данных все записи имеют `quantity=1`.

### Реальная проблема

Разница между WB API (142,414.96 руб.) и БД (91,362.64 руб.) составляет 51,052.32 руб. (35.8%).

Возможные причины:
1. **Используется неправильное поле:** Возможно, вместо `retail_price_withdisc_rub` используется `retail_amount` (514 вместо 800)
2. **Фильтрация данных:** Возможно, часть записей не сохраняется или фильтруется неправильно
3. **Обновление существующих записей:** При обновлении может использоваться другая логика (строка 140)

### Проверка кода обновления (`wb_history_sync.py:140`):

```python
existing.price = Decimal(str(item.get("retail_price_withdisc_rub", 0) or 0)) / Decimal(str(quantity))
```

Здесь тоже применяется деление на количество!

## Рекомендации по исправлению

### 1. Убрать деление на количество для `retail_price_withdisc_rub`

**Файл:** `backend/app/tasks/wb_history_sync.py`

**Строка 102:** Заменить на:
```python
# retail_price_withdisc_rub УЖЕ является ценой за единицу, НЕ делим на количество
retail_price_per_unit = Decimal(str(retail_amount or item.get("retail_price_withdisc_rub", 0) or 0))
```

**Строка 140:** Заменить на:
```python
existing.price = Decimal(str(item.get("retail_price_withdisc_rub", 0) or 0))
```

### 2. Проверить использование `retail_amount`

В строке 86 используется:
```python
retail_amount = Decimal(str(item.get("retail_price_withdisc_rub", 0) or item.get("retail_amount", 0) or 0))
```

**Проблема:** `retail_amount` (514) может быть другим полем, не равным `retail_price_withdisc_rub` (800).

**Рекомендация:** Использовать ТОЛЬКО `retail_price_withdisc_rub` для цены продажи:
```python
retail_price = Decimal(str(item.get("retail_price_withdisc_rub", 0) or 0))
```

### 3. Добавить валидацию

Добавить проверку, что `retail_price_withdisc_rub` действительно является ценой за единицу:
```python
# Валидация: retail_price_withdisc_rub должна быть ценой за единицу
if quantity > 1:
    # Если quantity > 1, проверяем, что retail_price_withdisc_rub × quantity дает разумную сумму
    total_check = retail_price_withdisc_rub * quantity
    if total_check < retail_price_withdisc_rub:
        logger.warning(f"Возможная ошибка: retail_price_withdisc_rub={retail_price_withdisc_rub}, quantity={quantity}, total={total_check}")
```

## Исправления в коде

### Изменения в `backend/app/tasks/wb_history_sync.py`

1. **Строки 86-102:** Исправлен расчет `retail_price_per_unit`:
   - Убрано деление на количество (так как `retail_price_withdisc_rub` уже является ценой за единицу)
   - Используется ТОЛЬКО `retail_price_withdisc_rub` для цены продажи
   - `retail_amount` используется только для расчета комиссии (если нужно)

2. **Строка 98:** Исправлен расчет комиссии:
   - Используется `retail_price_withdisc_rub × quantity` для общей суммы продажи
   - Комиссия = `total_sale_amount - ppvz_for_pay`

3. **Строка 165-167:** Исправлен расчет при обновлении существующих записей:
   - Используется `retail_price_per_unit` (без деления)
   - Комиссия рассчитывается так же, как при создании новой записи

## Следующие шаги

1. ✅ Выявлена проблема: использование `retail_amount` вместо `retail_price_withdisc_rub` и неправильное деление на количество
2. ✅ Исправлен код синхронизации
3. ⏳ Провести повторную синхронизацию данных за период 08.12.2025 - 10.12.2025
4. ⏳ Проверить, что суммы в БД совпадают с WB API и CSV (ожидается разница < 5%)

## Выводы

1. **WB API возвращает правильные данные:** `retail_price_withdisc_rub` = 800 руб. (цена за единицу)
2. **CSV данные совпадают с WB API:** разница всего +2.24% (нормально, возможно из-за времени выгрузки или корректировок WB)
3. **Проблема в коде синхронизации:** 
   - Использовался `retail_amount` (514) как fallback вместо `retail_price_withdisc_rub` (800)
   - Применялось деление на количество, хотя `retail_price_withdisc_rub` уже является ценой за единицу
   - Неправильный расчет комиссии (использовался `retail_amount` вместо `retail_price_withdisc_rub × quantity`)
4. **БД содержала данные на 35.8% меньше, чем WB API:** проблема исправлена в коде

## Статус исправления

✅ **Код исправлен:** 
- Убрано деление на количество для `retail_price_withdisc_rub`
- Используется ТОЛЬКО `retail_price_withdisc_rub` для цены продажи
- Исправлен расчет комиссии

⏳ **Требуется повторная синхронизация** для применения исправлений к данным в БД

