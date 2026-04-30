"""
Клиент для работы с Wildberries API
"""
import httpx
import ssl
import certifi
import warnings
import base64
import json
import asyncio
import time
from typing import List, Dict, Optional
from datetime import datetime, date
from decimal import Decimal
from app.config import settings
from app.utils.wb_parser import calculate_marketplace_commission
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception
from fastapi import HTTPException, status

# Подавляем предупреждения о небезопасных SSL запросах
# Это необходимо из-за проблемы с SSL сертификатом Wildberries
# (сертификат выдан на *.wildberries.global, а API доступен на api.wildberries.ru)
warnings.filterwarnings('ignore', message='Unverified HTTPS request')


def is_test_token(api_key: str) -> bool:
    """
    Проверяет, является ли токен тестовым

    Args:
        api_key: API токен Wildberries (JWT)

    Returns:
        True если токен тестовый, False иначе
    """
    try:
        # JWT токен состоит из трех частей, разделенных точками
        parts = api_key.split('.')
        if len(parts) != 3:
            return False

        # Декодируем payload (вторая часть)
        payload = parts[1]
        # Добавляем padding если нужно
        padding = len(payload) % 4
        if padding:
            payload += '=' * (4 - padding)

        decoded = base64.urlsafe_b64decode(payload)
        data = json.loads(decoded)

        # Тестовый токен имеет поле "t": true
        return data.get("t", False) is True
    except Exception:
        # Если не удалось декодировать, считаем что это не тестовый токен
        return False


def build_tls_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=certifi.where())
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.check_hostname = True
    return ctx


class WildberriesClient:
    """Клиент для взаимодействия с Wildberries API"""

    # URL для статистики продаж
    BASE_URL = "https://statistics-api.wildberries.ru"
    BASE_URL_SANDBOX = "https://statistics-api-sandbox.wildberries.ru"
    COMMON_API_URL = "https://common-api.wildberries.ru"
    # URL для рекламного API
    ADV_API_URL = "https://advert-api.wildberries.ru"
    DEFAULT_SCOPE_INTERVALS = {
        "stats": 2.0,
        "adv": 2.0,
    }

    def __init__(self, api_key: str):
        """
        Инициализация клиента

        Args:
            api_key: API токен Wildberries
        """
        self.api_key = api_key
        self.is_test = is_test_token(api_key)
        # Для тестовых токенов используем sandbox URL
        self.base_url = self.BASE_URL_SANDBOX if self.is_test else self.BASE_URL
        # Создаем TLS context с обязательной проверкой сертификатов
        tls_context = build_tls_context()
        # Увеличиваем таймауты для более надежного подключения
        timeout = httpx.Timeout(
            connect=10.0,  # Таймаут на подключение
            read=30.0,      # Таймаут на чтение
            write=10.0,     # Таймаут на запись
            pool=5.0        # Таймаут на получение соединения из пула
        )
        # Используем TLS context с обязательной проверкой сертификатов
        self.session = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": api_key},
            timeout=timeout,
            follow_redirects=True,
            verify=tls_context,
        )
        # Отдельный клиент для Adv API (использует тот же токен)
        self.adv_session = httpx.AsyncClient(
            base_url=self.ADV_API_URL,
            headers={"Authorization": api_key},
            timeout=timeout,
            follow_redirects=True,
            verify=tls_context,
        )
        self._next_allowed_at = {
            "stats": 0.0,
            "adv": 0.0,
        }

    @staticmethod
    def _extract_rate_limit_wait(response: httpx.Response) -> Optional[float]:
        for header_name in ("X-Ratelimit-Retry", "Retry-After", "X-Ratelimit-Reset"):
            raw_value = response.headers.get(header_name)
            if not raw_value:
                continue
            try:
                return max(float(raw_value), 1.0)
            except (TypeError, ValueError):
                continue

        return None

    async def _wait_for_rate_limit_slot(self, scope: str) -> None:
        wait_seconds = self._next_allowed_at.get(scope, 0.0) - time.time()
        if wait_seconds > 0:
            await asyncio.sleep(wait_seconds)

    def _remember_rate_limit(self, scope: str, response: httpx.Response) -> None:
        now = time.time()
        wait_seconds = self._extract_rate_limit_wait(response)

        if response.status_code == 429 and wait_seconds:
            self._next_allowed_at[scope] = max(self._next_allowed_at.get(scope, 0.0), now + wait_seconds)
            return

        remaining = response.headers.get("X-Ratelimit-Remaining")
        if remaining is not None:
            try:
                if int(remaining) <= 0 and wait_seconds:
                    self._next_allowed_at[scope] = max(self._next_allowed_at.get(scope, 0.0), now + wait_seconds)
                    return
            except (TypeError, ValueError):
                pass

        self._next_allowed_at[scope] = max(
            self._next_allowed_at.get(scope, 0.0),
            now + self.DEFAULT_SCOPE_INTERVALS.get(scope, 1.0),
        )

    async def _request_with_rate_limit(
        self,
        session: httpx.AsyncClient,
        scope: str,
        method: str,
        endpoint: str,
        **kwargs,
    ) -> httpx.Response:
        await self._wait_for_rate_limit_slot(scope)
        response = await session.request(method, endpoint, **kwargs)
        self._remember_rate_limit(scope, response)
        return response

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict:
        """
        Выполнение HTTP запроса с retry логикой

        Args:
            method: HTTP метод (GET, POST, etc.)
            endpoint: Endpoint API
            **kwargs: Дополнительные параметры запроса

        Returns:
            Ответ от API в виде словаря
        """
        response = await self._request_with_rate_limit(self.session, "stats", method, endpoint, **kwargs)
        if response.status_code == 404:
            # Детальная информация об ошибке 404
            error_text = response.text
            error_url = str(response.url)
            raise httpx.HTTPStatusError(
                f"404 Not Found: {endpoint}. URL: {error_url}. Response: {error_text}",
                request=response.request,
                response=response
            )
        response.raise_for_status()
        return response.json()

    async def ping(self) -> Dict:
        """
        Проверка подключения к API Wildberries

        Используется для проверки валидности токена и доступности API.
        Идеально подходит для токенов только на чтение данных.

        Для тестовых токенов использует endpoint статистики вместо ping.

        Returns:
            Ответ от API (обычно {"status": "ok"})
        """
        if self.is_test:
            # Для тестовых токенов пробуем использовать endpoint статистики
            # Вместо ping, так как common-api может не работать для тестовых токенов
            try:
                # Пробуем получить отчет за последние дни (минимальный запрос)
                from datetime import date, timedelta
                date_to = date.today().isoformat()
                date_from = (date.today() - timedelta(days=1)).isoformat()

                # Используем endpoint отчетов для проверки
                endpoint = "/api/v1/supplier/reportDetailByPeriod"
                params = {
                    "dateFrom": date_from,
                    "dateTo": date_to,
                    "limit": 1,
                    "rrdid": 0,
                }
                response = await self._request_with_rate_limit(self.session, "stats", "GET", endpoint, params=params)
                # Если получили ответ (даже пустой), токен валиден
                if response.status_code in (200, 404):
                    # 404 может означать что данных нет, но токен валиден
                    return {"status": "ok", "test": True}
                response.raise_for_status()
                return {"status": "ok", "test": True}
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 401:
                    # Неверный токен
                    raise
                # Для других ошибок считаем что токен валиден (может быть просто нет данных)
                return {"status": "ok", "test": True}

        # Для обычных токенов используем common-api ping
        tls_context = build_tls_context()
        timeout = httpx.Timeout(
            connect=10.0,
            read=30.0,
            write=10.0,
            pool=5.0
        )
        async with httpx.AsyncClient(
            base_url=self.COMMON_API_URL,
            headers={"Authorization": self.api_key},
            timeout=timeout,
            follow_redirects=True,
            verify=tls_context,
        ) as client:
            response = await client.get("/ping")
            response.raise_for_status()
            return response.json()

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, min=60, max=300),
        retry=retry_if_exception(lambda e: (isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 429) or
                                 (isinstance(e, Exception) and "429" in str(e)))
    )
    async def get_sales(
        self, date_from: str, date_to: str, flag: int = 1
    ) -> List[Dict]:
        """
        Получение данных о продажах за период.
        Приоритетно использует reportDetailByPeriod (v5), так как он содержит
        полные финансовые данные, включая логистику, хранение и штрафы как отдельные записи.
        """
        import logging
        logger = logging.getLogger(__name__)

        try:
            logger.info(f"WB API: Получение полных данных через reportDetailByPeriod для {date_from} - {date_to}")
            return await self.get_sales_from_report(date_from, date_to)
        except Exception as e:
            logger.warning(f"WB API: Ошибка reportDetailByPeriod: {e}. Пробуем стандартный /api/v1/supplier/sales")

            endpoint = "/api/v1/supplier/sales"
            params = {
                "dateFrom": date_from,
                "dateTo": date_to,
                "flag": flag,
            }

            try:
                response = await self.session.request("GET", endpoint, params=params)
                response.raise_for_status()
                return response.json()
            except Exception as e2:
                logger.error(f"WB API: Ошибка обоих методов: {e2}")
                raise

    async def get_orders(
        self, date_from: str, date_to: str, flag: int = 0
    ) -> List[Dict]:
        """
        Получение заказов за период

        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)
            flag: Флаг (0 - все заказы, 1 - только новые)

        Returns:
            Список заказов
        """
        endpoint = "/api/v1/supplier/orders"
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
            "flag": flag,
        }
        return await self._make_request("GET", endpoint, params=params)

    async def get_payments(
        self, date_from: str, date_to: str
    ) -> List[Dict]:
        """
        Получение начислений за период

        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)

        Returns:
            Список начислений
        """
        endpoint = "/api/v1/supplier/payment"
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
        }
        return await self._make_request("GET", endpoint, params=params)

    async def get_stocks(self, warehouse_id: Optional[int] = None) -> List[Dict]:
        """
        Получение остатков товаров

        Args:
            warehouse_id: ID склада (опционально)

        Returns:
            Список остатков
        """
        # Используем правильный endpoint согласно документации WB API
        endpoint = "/api/v1/supplier/stocks"
        params = {}
        if warehouse_id:
            params["warehouseId"] = warehouse_id
        if params:
            return await self._make_request("GET", endpoint, params=params)
        else:
            return await self._make_request("GET", endpoint)

    async def get_incomes(
        self, date_from: str, date_to: str
    ) -> List[Dict]:
        """
        Получение поступлений товаров за период

        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)

        Returns:
            Список поступлений
        """
        endpoint = "/api/v1/supplier/incomes"
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
        }
        return await self._make_request("GET", endpoint, params=params)

    async def get_sales_from_report(
        self, date_from: str, date_to: str
    ) -> List[Dict]:
        """
        Получение данных о продажах через reportDetailByPeriod
        (альтернативный метод для токенов только на чтение)

        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)

        Returns:
            Список продаж в формате, совместимом с get_sales
        """
        import logging
        logger = logging.getLogger(__name__)

        all_sales = []
        rrdid = 0
        limit = 100000  # Максимальный лимит для получения всех данных

        try:
            # API v5 возвращает все данные за период сразу, без пагинации через rrdid
            # Пробуем сначала получить все данные через v5
            report = await self.get_report_detail_by_period(
                date_from, date_to, limit=limit, rrdid=rrdid
            )

            # API v5 может возвращать данные как:
            # 1. Массив напрямую: [...]
            # 2. Объект с данными: {"data": [...]} или просто список
            if isinstance(report, list):
                data = report
            else:
                data = report if isinstance(report, list) else report.get("data", report)
                if isinstance(data, dict):
                    data = []

            # Если v5 вернул данные, обрабатываем их
            if data and len(data) > 0:
                logger.info(f"WB API: Получено {len(data)} записей из reportDetailByPeriod (v5) для периода {date_from} - {date_to}")

                # Проверяем диапазон дат в полученных данных
                dates_in_data = []
                for item in data[:10]:  # Проверяем первые 10 записей
                    sale_date = (
                        item.get("rr_dt") or
                        item.get("date_from") or
                        item.get("dateFrom") or
                        item.get("sale_dt") or
                        item.get("saleDt") or
                        ""
                    )
                    if sale_date:
                        dates_in_data.append(sale_date)
                if dates_in_data:
                    logger.info(f"WB API v5: Примеры дат в данных: {dates_in_data[:5]}")

                # Преобразуем данные отчета в формат продаж
                # API v5 reportDetailByPeriod возвращает детальные финансовые данные
                for idx, item in enumerate(data):
                    # Логируем первый элемент для отладки
                    if idx == 0 and len(all_sales) == 0:
                        logger.info(f"WB API: Первая запись из reportDetailByPeriod. Доступные поля: {list(item.keys())}")
                        logger.info(f"WB API: Пример значений: retail_amount={item.get('retail_amount')}, "
                                 f"ppvz_for_pay={item.get('ppvz_for_pay')}, delivery_rub={item.get('delivery_rub')}, "
                                 f"storage_fee={item.get('storage_fee')}, penalty={item.get('penalty')}, "
                                 f"acceptance={item.get('acceptance')}")

                    # Расчёт расходов из финансового отчёта:
                    # API v5 может использовать snake_case или camelCase, проверяем оба варианта
                    # Также проверяем альтернативные названия полей
                    retail_amount = float(
                        item.get("retail_amount", 0) or
                        item.get("retailAmount", 0) or
                        item.get("retail_price_withdisc_rub", 0) or
                        item.get("retailPriceWithdiscRub", 0) or 0
                    )
                    ppvz_for_pay = float(
                        item.get("ppvz_for_pay", 0) or
                        item.get("ppvzForPay", 0) or
                        item.get("ppvz_for_pay", 0) or 0
                    )
                    delivery_rub = float(
                        item.get("delivery_rub", 0) or
                        item.get("deliveryRub", 0) or
                        item.get("delivery_rub", 0) or 0
                    )
                    storage_fee = float(
                        item.get("storage_fee", 0) or
                        item.get("storageFee", 0) or
                        item.get("paid_storage", 0) or 0
                    )
                    penalty = float(
                        item.get("penalty", 0) or
                        item.get("penalty", 0) or 0
                    )
                    acceptance = float(
                        item.get("acceptance", 0) or
                        item.get("acceptance", 0) or
                        item.get("paid_acceptance", 0) or 0
                    )
                    # Эквайринг (платежная комиссия)
                    acquiring_fee = float(
                        item.get("acquiring_fee", 0) or
                        item.get("acquiringFee", 0) or
                        item.get("payment_processing", 0) or 0
                    )
                    # Реклама (промо-акции)
                    supplier_promo = float(
                        item.get("supplier_promo", 0) or
                        item.get("supplierPromo", 0) or 0
                    )
                    # Компенсация скидки по программе лояльности (cashback_commission_change)
                    # Появилось 20 сентября 2025, ранее значения были в additional_payment
                    cashback_commission_change = float(
                        item.get("cashback_commission_change", 0) or
                        item.get("cashbackCommissionChange", 0) or
                        item.get("additional_payment", 0) or 0
                    )

                    quantity = int(item.get("quantity", 1) or 1)
                    if quantity == 0:
                        quantity = 1

                    # Полная комиссия WB = валовая сумма товара - к перечислению - эквайринг.
                    # ppvz_sales_commission оставляем только как fallback: это не вся ставка кВВ.
                    fallback_commission = float(
                        item.get("ppvz_sales_commission", 0) or
                        item.get("ppvzSalesCommission", 0) or
                        item.get("commissionAmount", 0) or
                        item.get("commission", 0) or
                        0
                    )
                    retail_price_withdisc_rub = float(
                        item.get("retail_price_withdisc_rub", 0) or
                        item.get("retailPriceWithdiscRub", 0) or
                        0
                    )
                    total_sale_amount = retail_price_withdisc_rub * abs(quantity or 1)
                    commission = float(calculate_marketplace_commission(
                        Decimal(str(total_sale_amount)),
                        Decimal(str(ppvz_for_pay)),
                        Decimal(str(acquiring_fee)),
                        Decimal(str(fallback_commission)),
                    ))
                    # Логистика = только доставка и приёмка (без хранения и штрафов - они отдельно)
                    logistics = delivery_rub + acceptance

                    # Логируем расчет для первой записи
                    if idx == 0 and len(all_sales) == 0:
                        logger.info(f"WB API: Расчет расходов для первой записи: "
                                 f"commission={commission}, logistics={logistics}, "
                                 f"retail_amount={retail_amount}, ppvz_for_pay={ppvz_for_pay}")

                    # Определение типа доставки из отчета
                    # В reportDetailByPeriod тип доставки может быть в поле saleType или определяться по warehouse_name
                    sale_type = item.get("saleType") or item.get("sale_type")
                    warehouse_name = item.get("warehouse_name") or item.get("warehouseName")

                    if sale_type is not None:
                        delivery_type = "FBO" if sale_type == 1 else "FBS"
                    elif warehouse_name:
                        delivery_type = "FBO"
                    else:
                        delivery_type = "FBS"

                    # Определяем дату продажи (API v5 может использовать разные поля)
                    sale_date = (
                        item.get("rr_dt") or
                        item.get("date_from") or
                        item.get("dateFrom") or
                        item.get("sale_dt") or
                        item.get("saleDt") or
                        ""
                    )

                    retail_price_withdisc_rub = float(
                        item.get("retail_price_withdisc_rub", 0) or
                        item.get("retailPriceWithdiscRub", 0) or
                        0
                    )
                    # В reportDetailByPeriod retail_price_withdisc_rub - цена единицы.
                    # retail_amount - агрегированная сумма строки и не должна заменять цену.
                    retail_price_per_unit = retail_price_withdisc_rub
                    if retail_price_per_unit == 0 and quantity > 0:
                        retail_price_per_unit = retail_amount / quantity

                    sale = {
                        "nmId": str(item.get("nm_id", "") or item.get("nmId", "")),
                        "supplierArticle": (
                            item.get("sa_name", "") or
                            item.get("saName", "") or
                            item.get("supplier_article", "") or
                            item.get("supplierArticle", "")
                        ),
                        "date": sale_date,
                        "priceWithDisc": retail_price_per_unit,
                        "quantity": quantity,
                        "commissionAmount": commission,
                        "forPay": ppvz_for_pay,
                        "deliveryRub": logistics,
                        # Передаем дополнительные расходы отдельно
                        "storageFee": storage_fee,
                        "penalty": penalty,
                        "acquiringFee": acquiring_fee,
                        "supplierPromo": supplier_promo,
                        "cashbackCommissionChange": cashback_commission_change,
                        "category": (
                            item.get("subject_name", "") or
                            item.get("subjectName", "") or
                            item.get("category", "")
                        ),
                        "brand": (
                            item.get("brand_name", "") or
                            item.get("brandName", "") or
                            item.get("brand", "")
                        ),
                        "saleType": sale_type,
                        "warehouseName": warehouse_name,
                        "deliveryType": delivery_type,
                        # Поля классификации из API v5
                        "doc_type_name": item.get("doc_type_name", ""),
                        "supplier_oper_name": item.get("supplier_oper_name", ""),
                        "expenseTypes": item.get("expense_types", "") or item.get("expenseTypes", ""),
                        "odid": str(item.get("odid", "") or item.get("rrd_id", "")),
                    }
                    all_sales.append(sale)

                logger.info(f"WB API: Всего получено {len(all_sales)} продаж из reportDetailByPeriod (v5) для периода {date_from} - {date_to}")

                # Проверяем диапазон дат в преобразованных данных
                if all_sales:
                    sales_dates = [s.get("date", "") for s in all_sales[:10]]
                    logger.info(f"WB API v5: Примеры дат в преобразованных продажах: {sales_dates[:5]}")
                    # Проверяем, все ли даты попадают в запрошенный период
                    from datetime import datetime
                    try:
                        date_from_dt = datetime.strptime(date_from, "%Y-%m-%d")
                        date_to_dt = datetime.strptime(date_to, "%Y-%m-%d")
                        dates_in_range = 0
                        dates_out_of_range = 0
                        for sale in all_sales[:100]:  # Проверяем первые 100
                            sale_date_str = sale.get("date", "")
                            if sale_date_str:
                                try:
                                    sale_date_dt = datetime.fromisoformat(sale_date_str.replace("Z", "+00:00"))
                                    if date_from_dt.date() <= sale_date_dt.date() <= date_to_dt.date():
                                        dates_in_range += 1
                                    else:
                                        dates_out_of_range += 1
                                except:
                                    pass
                        logger.info(f"WB API v5: Дат в диапазоне {date_from} - {date_to}: {dates_in_range}, вне диапазона: {dates_out_of_range}")
                    except Exception as e:
                        logger.warning(f"WB API v5: Ошибка проверки диапазона дат: {e}")

                return all_sales

            # Если v5 не вернул данные, пробуем v1 с пагинацией
            logger.info(f"WB API: v5 не вернул данные, пробуем v1 с пагинацией")
            rrdid = 0
            while True:
                # Для v1 используем явно v1 endpoint
                endpoint_v1 = "/api/v1/supplier/reportDetailByPeriod"
                params_v1 = {
                    "dateFrom": date_from,
                    "dateTo": date_to,
                    "limit": limit,
                    "rrdid": rrdid,
                }

                try:
                    report = await self._make_request("GET", endpoint_v1, params=params_v1)
                except Exception as e:
                    logger.warning(f"WB API v1: Ошибка {e}")
                    break

                # API v1 может возвращать данные в разных форматах
                if isinstance(report, list):
                    data = report
                else:
                    data = report if isinstance(report, list) else report.get("data", report)
                    if isinstance(data, dict):
                        data = []

                if not data:
                    logger.info(f"WB API: Нет данных в reportDetailByPeriod (v1) для периода {date_from} - {date_to}")
                    break

                logger.info(f"WB API: Получено {len(data)} записей из reportDetailByPeriod (v1)")

                # Преобразуем данные отчета в формат продаж (v1)
                for idx, item in enumerate(data):
                    # Логируем первый элемент для отладки
                    if idx == 0 and len(all_sales) == 0:
                        logger.info(f"WB API v1: Первая запись. Доступные поля: {list(item.keys())}")

                    # Расчёт расходов из финансового отчёта (v1 формат)
                    retail_amount = float(item.get("retail_amount", 0) or item.get("retailAmount", 0) or 0)
                    ppvz_for_pay = float(item.get("ppvz_for_pay", 0) or item.get("ppvzForPay", 0) or 0)
                    delivery_rub = float(item.get("delivery_rub", 0) or item.get("deliveryRub", 0) or 0)
                    storage_fee = float(item.get("storage_fee", 0) or item.get("storageFee", 0) or 0)
                    penalty = float(item.get("penalty", 0) or 0)
                    acceptance = float(item.get("acceptance", 0) or 0)
                    acquiring_fee = float(
                        item.get("acquiring_fee", 0) or
                        item.get("acquiringFee", 0) or
                        item.get("payment_processing", 0) or 0
                    )
                    supplier_promo = float(
                        item.get("supplier_promo", 0) or
                        item.get("supplierPromo", 0) or 0
                    )
                    # Компенсация скидки по программе лояльности (cashback_commission_change)
                    # Появилось 20 сентября 2025, ранее значения были в additional_payment
                    cashback_commission_change = float(
                        item.get("cashback_commission_change", 0) or
                        item.get("cashbackCommissionChange", 0) or
                        item.get("additional_payment", 0) or 0
                    )

                    quantity = int(item.get("quantity", 1) or 1)
                    if quantity == 0:
                        quantity = 1

                    fallback_commission = float(
                        item.get("ppvz_sales_commission", 0) or
                        item.get("ppvzSalesCommission", 0) or
                        item.get("commissionAmount", 0) or
                        item.get("commission", 0) or
                        0
                    )
                    retail_price_withdisc_rub = float(
                        item.get("retail_price_withdisc_rub", 0) or
                        item.get("retailPriceWithdiscRub", 0) or
                        0
                    )
                    total_sale_amount = retail_price_withdisc_rub * abs(quantity or 1)
                    commission = float(calculate_marketplace_commission(
                        Decimal(str(total_sale_amount)),
                        Decimal(str(ppvz_for_pay)),
                        Decimal(str(acquiring_fee)),
                        Decimal(str(fallback_commission)),
                    ))
                    # Логистика = только доставка и приёмка (без хранения и штрафов - они отдельно)
                    logistics = delivery_rub + acceptance

                    retail_price_withdisc_rub = float(
                        item.get("retail_price_withdisc_rub", 0) or
                        item.get("retailPriceWithdiscRub", 0) or
                        0
                    )
                    # В reportDetailByPeriod retail_price_withdisc_rub - цена единицы.
                    # retail_amount - агрегированная сумма строки и не должна заменять цену.
                    retail_price_per_unit = retail_price_withdisc_rub
                    if retail_price_per_unit == 0 and quantity > 0:
                        retail_price_per_unit = retail_amount / quantity

                    sale_type = item.get("saleType") or item.get("sale_type")
                    warehouse_name = item.get("warehouse_name") or item.get("warehouseName")

                    if sale_type is not None:
                        delivery_type = "FBO" if sale_type == 1 else "FBS"
                    elif warehouse_name:
                        delivery_type = "FBO"
                    else:
                        delivery_type = "FBS"

                    sale = {
                        "nmId": str(item.get("nm_id", "") or item.get("nmId", "")),
                        "supplierArticle": (
                            item.get("sa_name", "") or
                            item.get("saName", "") or
                            item.get("supplier_article", "") or
                            item.get("supplierArticle", "")
                        ),
                        "date": (
                            item.get("rr_dt") or
                            item.get("date_from") or
                            item.get("dateFrom") or
                            item.get("sale_dt") or
                            item.get("saleDt") or
                            ""
                        ),
                        "priceWithDisc": retail_price_per_unit,
                        "quantity": quantity,
                        "commissionAmount": commission,
                        "forPay": ppvz_for_pay,
                        "deliveryRub": logistics,
                        # Передаем дополнительные расходы отдельно
                        "storageFee": storage_fee,
                        "penalty": penalty,
                        "acquiringFee": acquiring_fee,
                        "supplierPromo": supplier_promo,
                        "cashbackCommissionChange": cashback_commission_change,
                        "category": (
                            item.get("subject_name", "") or
                            item.get("subjectName", "") or
                            item.get("category", "")
                        ),
                        "brand": (
                            item.get("brand_name", "") or
                            item.get("brandName", "") or
                            item.get("brand", "")
                        ),
                        "saleType": sale_type,
                        "warehouseName": warehouse_name,
                        "deliveryType": delivery_type,
                        # Поля классификации из API v5
                        "doc_type_name": item.get("doc_type_name", ""),
                        "supplier_oper_name": item.get("supplier_oper_name", ""),
                        "expenseTypes": item.get("expense_types", "") or item.get("expenseTypes", ""),
                        "odid": str(item.get("odid", "") or item.get("rrd_id", "")),
                    }
                    all_sales.append(sale)

                # Проверяем, есть ли еще данные для загрузки (v1 пагинация)
                cursor = report.get("cursor", {}) if isinstance(report, dict) else {}
                next_rrdid = cursor.get("rrdid")
                if not next_rrdid or next_rrdid == rrdid:
                    break
                rrdid = next_rrdid

            logger.info(f"WB API: Всего получено {len(all_sales)} продаж из reportDetailByPeriod")
            return all_sales
        except HTTPException as e:
            logger.error(f"WB API: Ошибка HTTP при получении reportDetailByPeriod: {e.status_code} - {e.detail}")
            raise
        except httpx.HTTPStatusError as e:
            error_text = e.response.text[:500] if hasattr(e.response, 'text') else "Нет текста ошибки"
            logger.error(f"WB API: HTTP ошибка {e.response.status_code} при получении reportDetailByPeriod: {error_text}")
            logger.error(f"WB API: URL запроса: {e.request.url if hasattr(e.request, 'url') else 'N/A'}")
            raise
        except Exception as e:
            logger.error(f"WB API: Ошибка {type(e).__name__} при получении reportDetailByPeriod: {str(e)}")
            import traceback
            logger.error(f"WB API: Traceback: {traceback.format_exc()}")
            raise

    async def get_report_detail_by_period(
        self, date_from: str, date_to: str, limit: int = 100, rrdid: int = 0
    ) -> Dict:
        """
        Получение детального отчета за период (финансовый отчёт)

        Использует API v5 для получения полных финансовых данных.
        Документация: https://dev.wildberries.ru/ru/openapi/financial-reports-and-accounting

        API v5 использует другой формат:
        - Endpoint: /api/v5/supplier/reportDetailByPeriod
        - Параметры: dateFrom (RFC3339), period (weekly/daily)
        - Возвращает массив объектов напрямую

        Args:
            date_from: Дата начала периода (формат: YYYY-MM-DD)
            date_to: Дата окончания периода (формат: YYYY-MM-DD)
            limit: Лимит записей (не используется в v5)
            rrdid: ID для пагинации (не используется в v5)

        Returns:
            Детальный отчет (массив объектов или словарь с данными)
        """
        import logging
        logger = logging.getLogger(__name__)

        # Пробуем сначала API v5 (рекомендуемый)
        endpoint_v5 = "/api/v5/supplier/reportDetailByPeriod"
        # API v5 использует RFC3339 формат даты и параметр period
        # Преобразуем YYYY-MM-DD в RFC3339
        from datetime import datetime
        try:
            date_from_dt = datetime.strptime(date_from, "%Y-%m-%d")
            date_to_dt = datetime.strptime(date_to, "%Y-%m-%d")
            # Для v5 используем dateFrom и dateTo в формате RFC3339
            # API v5 требует оба параметра согласно ошибке: "missing dateTo params"
            # isoformat() уже возвращает формат с T, нужно только добавить время и Z
            date_from_rfc3339 = date_from_dt.replace(hour=0, minute=0, second=0, microsecond=0).isoformat() + "Z"
            date_to_rfc3339 = date_to_dt.replace(hour=23, minute=59, second=59, microsecond=0).isoformat() + "Z"
            params_v5 = {
                "dateFrom": date_from_rfc3339,
                "dateTo": date_to_rfc3339,  # API v5 требует dateTo
                "period": "daily"  # daily для детализации по дням, weekly для недель
            }
            logger.info(f"WB API v5: Запрос с параметрами dateFrom={date_from_rfc3339}, dateTo={date_to_rfc3339}, period=daily")
        except Exception as e:
            logger.warning(f"Ошибка преобразования даты для v5: {e}, используем v1")
            params_v5 = None

        # Пробуем API v5
        if params_v5:
            try:
                response = await self._request_with_rate_limit(self.session, "stats", "GET", endpoint_v5, params=params_v5)
                if response.status_code == 200:
                    data = response.json()
                    logger.info(f"WB API v5: Успешно получены данные, тип ответа: {type(data)}")
                    # API v5 возвращает массив напрямую или может быть обёрнут
                    if isinstance(data, list):
                        # Фильтруем данные по датам, если API вернул больше чем запрошено
                        filtered_data = []
                        date_from_dt = datetime.strptime(date_from, "%Y-%m-%d").date()
                        date_to_dt = datetime.strptime(date_to, "%Y-%m-%d").date()

                        for item in data:
                            # Пытаемся извлечь дату из записи
                            sale_date_str = (
                                item.get("rr_dt") or
                                item.get("date_from") or
                                item.get("dateFrom") or
                                item.get("sale_dt") or
                                item.get("saleDt") or
                                ""
                            )
                            if sale_date_str:
                                try:
                                    # Парсим дату
                                    if isinstance(sale_date_str, str):
                                        if "T" in sale_date_str:
                                            sale_date_dt = datetime.fromisoformat(sale_date_str.replace("Z", "+00:00")).date()
                                        else:
                                            sale_date_dt = datetime.strptime(sale_date_str, "%Y-%m-%d").date()
                                    else:
                                        sale_date_dt = sale_date_str

                                    # Проверяем, попадает ли дата в запрошенный диапазон
                                    if date_from_dt <= sale_date_dt <= date_to_dt:
                                        filtered_data.append(item)
                                except Exception as e:
                                    # Если не удалось распарсить дату, включаем запись (на всякий случай)
                                    logger.warning(f"WB API v5: Не удалось распарсить дату {sale_date_str}: {e}")
                                    filtered_data.append(item)
                            else:
                                # Если даты нет, включаем запись (на всякий случай)
                                filtered_data.append(item)

                        if len(filtered_data) != len(data):
                            logger.info(f"WB API v5: Отфильтровано {len(data) - len(filtered_data)} записей вне диапазона {date_from} - {date_to}")

                        return filtered_data
                    elif isinstance(data, dict):
                        # Может быть обёрнут в объект
                        return data.get("data", data)
                    return data
                elif response.status_code == 204:
                    # Нет данных за период
                    logger.info(f"WB API v5: Нет данных за период {date_from} - {date_to}")
                    return []
                else:
                    # Детальная информация об ошибке
                    try:
                        error_json = response.json()
                        error_text = str(error_json)[:500]
                    except:
                        error_text = response.text[:500] if hasattr(response, 'text') else "Нет текста ошибки"
                    logger.warning(f"WB API v5: Статус {response.status_code}, ошибка: {error_text}")
                    logger.warning(f"WB API v5: URL запроса: {response.url if hasattr(response, 'url') else 'N/A'}")
                    logger.warning(f"WB API v5: Пробуем v1")
            except httpx.HTTPStatusError as e:
                error_text = e.response.text[:500] if hasattr(e.response, 'text') else "Нет текста ошибки"
                logger.error(f"WB API v5: HTTP ошибка {e.response.status_code}: {error_text}")
                logger.error(f"WB API v5: URL запроса: {e.request.url if hasattr(e.request, 'url') else 'N/A'}")
                logger.error(f"WB API v5: Параметры запроса: {params_v5}")
            except Exception as e:
                logger.error(f"WB API v5: Ошибка {type(e).__name__}: {str(e)}, пробуем v1")

        # Fallback на API v1 (для обратной совместимости)
        endpoint_v1 = "/api/v1/supplier/reportDetailByPeriod"
        params_v1 = {
            "dateFrom": date_from,
            "dateTo": date_to,
            "limit": limit,
            "rrdid": rrdid,
        }

        # Для тестовых токенов делаем запрос напрямую к sandbox API
        if self.is_test:
            try:
                response = await self._request_with_rate_limit(self.session, "stats", "GET", endpoint_v1, params=params_v1)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Sandbox API не поддерживает этот endpoint. Используйте реальный API-ключ Wildberries для синхронизации данных."
                    )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Ошибка Wildberries API: {e.response.status_code} - {e.response.text[:200]}"
                )
            except httpx.RequestError as e:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Ошибка подключения к Wildberries API: {str(e)}"
                )
        try:
            return await self._make_request("GET", endpoint_v1, params=params_v1)
        except httpx.HTTPStatusError as e:
            error_text = e.response.text[:500] if hasattr(e.response, 'text') else "Нет текста ошибки"
            logger.error(f"WB API v1: HTTP ошибка {e.response.status_code}: {error_text}")
            logger.error(f"WB API v1: URL запроса: {e.request.url if hasattr(e.request, 'url') else 'N/A'}")
            logger.error(f"WB API v1: Параметры запроса: {params_v1}")
            raise
        except Exception as e:
            logger.error(f"WB API v1: Ошибка {type(e).__name__}: {str(e)}")
            raise

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def get_advertising_balance(self) -> Dict:
        """
        Получение баланса рекламного счета

        Returns:
            Словарь с данными баланса: {"balance": float, "net": float}
        """
        try:
            response = await self._request_with_rate_limit(self.adv_session, "adv", "GET", "/adv/v1/balance")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Токен не имеет доступа к Adv API"
                )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Ошибка Adv API при получении баланса: {e.response.status_code} - {e.response.text[:200]}"
            )

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, min=60, max=300),
        retry=retry_if_exception(lambda e: isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 429)
    )
    async def get_advertising_campaigns(self) -> List[Dict]:
        """
        Получает список всех рекламных кампаний.

        Основной путь: GET /adv/v1/promotion/count (актуальный метод списка кампаний).
        Fallback: POST /adv/v1/promotion/adverts (legacy).

        Статусы: 9 - идут показы, 11 - пауза, 7 - завершена (архив).
        Берем 7, 9, 11, чтобы не потерять исторические расходы.

        Returns:
            Список словарей с данными о кампаниях, включая advertId
        """
        import logging
        logger = logging.getLogger(__name__)

        try:
            response = await self._request_with_rate_limit(
                self.adv_session,
                "adv",
                "GET",
                "/adv/v1/promotion/count",
            )
            response.raise_for_status()

            data = response.json()
            campaigns: List[Dict] = []

            if isinstance(data, dict):
                # Актуальный формат: {"adverts": [{"type":..., "status":..., "advert_list": [...]}, ...]}
                adverts_groups = data.get("adverts")
                if isinstance(adverts_groups, list):
                    for group in adverts_groups:
                        if not isinstance(group, dict):
                            continue
                        items = group.get("advert_list") or group.get("advertList") or []
                        if not isinstance(items, list):
                            continue

                        for item in items:
                            if not isinstance(item, dict):
                                continue
                            advert_id = (
                                item.get("advertId")
                                or item.get("advert_id")
                                or item.get("id")
                                or item.get("campaignId")
                                or item.get("campaign_id")
                            )
                            if advert_id is None:
                                continue

                            merged = {
                                **item,
                                "type": group.get("type"),
                                "status": group.get("status"),
                            }
                            campaigns.append(merged)

                # Legacy/альтернативный формат: словарь {type_or_status: [кампании]}
                else:
                    for _campaign_type, by_status in data.items():
                        if not isinstance(by_status, dict):
                            continue

                        for _status_name, items in by_status.items():
                            if not isinstance(items, list):
                                continue

                            for item in items:
                                if not isinstance(item, dict):
                                    continue
                                advert_id = (
                                    item.get("advertId")
                                    or item.get("advert_id")
                                    or item.get("id")
                                    or item.get("campaignId")
                                    or item.get("campaign_id")
                                )
                                if advert_id is None:
                                    continue
                                campaigns.append(item)

            logger.info(f"Adv API: Получено {len(campaigns)} кампаний через /adv/v1/promotion/count")
            return campaigns

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Токен не имеет доступа к Adv API"
                )
            elif e.response.status_code == 429:
                raise
            elif e.response.status_code != 404:
                logger.error(
                    f"Adv API: Ошибка /adv/v1/promotion/count: {e.response.status_code} - {e.response.text[:200]}"
                )

            logger.warning("Adv API: fallback на legacy endpoint /adv/v1/promotion/adverts")

            try:
                params = {
                    "status": "7,9,11",
                    "type": "4,5,6,7,8,9",
                }
                fallback_response = await self._request_with_rate_limit(
                    self.adv_session,
                    "adv",
                    "POST",
                    "/adv/v1/promotion/adverts",
                    params=params,
                )
                fallback_response.raise_for_status()
                fallback_data = fallback_response.json()
                if isinstance(fallback_data, list):
                    logger.info(f"Adv API: Получено {len(fallback_data)} кампаний через legacy endpoint")
                    return fallback_data
                return []
            except httpx.HTTPStatusError as fallback_error:
                if fallback_error.response.status_code == 401:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Токен не имеет доступа к Adv API"
                    )
                if fallback_error.response.status_code == 429:
                    raise
                logger.error(
                    "Adv API: Ошибка при получении списка кампаний (primary + fallback): "
                    f"{fallback_error.response.status_code} - {fallback_error.response.text[:200]}"
                )
                return []
        except Exception as e:
            logger.error(f"Adv API: Неожиданная ошибка при получении списка кампаний: {e}")
            return []

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def get_advertising_stats(self, campaign_ids: List[int], date_from: str, date_to: str) -> List[Dict]:
        """
        Запрашивает статистику по списку ID.

        Основной путь: GET /adv/v3/fullstats (актуальный).
        Fallback: POST /adv/v2/fullstats (legacy).

        Args:
            campaign_ids: Список ID кампаний (максимум 100 за запрос, разбивается на батчи)
            date_from: Дата начала периода (YYYY-MM-DD)
            date_to: Дата окончания периода (YYYY-MM-DD)

        Returns:
            Список словарей со статистикой по кампаниям
        """
        import logging
        import asyncio
        logger = logging.getLogger(__name__)

        if not campaign_ids:
            logger.info("Adv API: Список ID кампаний пуст, возвращаем пустой список")
            return []

        # Разбиваем на батчи умеренного размера, чтобы снизить риск 429
        batch_size = 25
        all_stats = []

        for i in range(0, len(campaign_ids), batch_size):
            batch = campaign_ids[i:i + batch_size]

            # Формируем payload для POST запроса
            payload = [
                {
                    "id": advert_id,
                    "interval": {
                        "begin": date_from,
                        "end": date_to
                    }
                } for advert_id in batch
            ]

            # Перебираем батчи с локальным ретраем, чтобы 429 не перезапускал весь метод
            max_batch_attempts = 6
            attempt = 0
            while attempt < max_batch_attempts:
                attempt += 1
                try:
                    # Задержка между батчами/повторами
                    if i > 0 or attempt > 1:
                        await asyncio.sleep(1)

                    ids_param = ",".join(str(item["id"]) for item in payload)
                    response = await self._request_with_rate_limit(
                        self.adv_session,
                        "adv",
                        "GET",
                        "/adv/v3/fullstats",
                        params={
                            "ids": ids_param,
                            "beginDate": date_from,
                            "endDate": date_to,
                        },
                    )
                    response.raise_for_status()

                    data = response.json()
                    if isinstance(data, list):
                        all_stats.extend(data)
                        logger.info(
                            f"Adv API: Получено статистики по {len(data)} кампаниям "
                            f"через /adv/v3/fullstats (батч {i // batch_size + 1}, попытка {attempt})"
                        )
                    else:
                        logger.warning(
                            f"Adv API: Неожиданный формат ответа для батча {i // batch_size + 1}: {type(data)}"
                        )
                    break

                except httpx.HTTPStatusError as e:
                    if e.response.status_code == 401:
                        raise HTTPException(
                            status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Токен не имеет доступа к Adv API"
                        )

                    if e.response.status_code == 429:
                        wait_seconds = self._extract_rate_limit_wait(e.response) or min(60 * attempt, 300)
                        logger.warning(
                            "Adv API: 429 на /adv/v3/fullstats (батч %s, попытка %s/%s). Ожидание %.0f сек.",
                            i // batch_size + 1,
                            attempt,
                            max_batch_attempts,
                            wait_seconds,
                        )
                        if attempt >= max_batch_attempts:
                            logger.error(
                                "Adv API: Превышено число попыток для батча %s из-за 429",
                                i // batch_size + 1,
                            )
                            break
                        await asyncio.sleep(wait_seconds)
                        continue

                    if e.response.status_code == 404:
                        logger.warning(
                            f"Adv API: /adv/v3/fullstats не найден, fallback на /adv/v2/fullstats "
                            f"для батча {i // batch_size + 1}"
                        )
                        try:
                            fallback_response = await self._request_with_rate_limit(
                                self.adv_session,
                                "adv",
                                "POST",
                                "/adv/v2/fullstats",
                                json=payload,
                                headers={"Content-Type": "application/json"}
                            )
                            fallback_response.raise_for_status()
                            fallback_data = fallback_response.json()
                            if isinstance(fallback_data, list):
                                all_stats.extend(fallback_data)
                                logger.info(
                                    f"Adv API: Получено статистики по {len(fallback_data)} кампаниям "
                                    f"через legacy /adv/v2/fullstats (батч {i // batch_size + 1})"
                                )
                            else:
                                logger.warning(
                                    f"Adv API: Неожиданный формат legacy ответа для батча {i // batch_size + 1}: "
                                    f"{type(fallback_data)}"
                                )
                            break
                        except httpx.HTTPStatusError as fallback_e:
                            if fallback_e.response.status_code == 401:
                                raise HTTPException(
                                    status_code=status.HTTP_401_UNAUTHORIZED,
                                    detail="Токен не имеет доступа к Adv API"
                                )
                            if fallback_e.response.status_code == 429:
                                wait_seconds = self._extract_rate_limit_wait(fallback_e.response) or min(60 * attempt, 300)
                                logger.warning(
                                    "Adv API: 429 на fallback /adv/v2/fullstats (батч %s, попытка %s/%s). Ожидание %.0f сек.",
                                    i // batch_size + 1,
                                    attempt,
                                    max_batch_attempts,
                                    wait_seconds,
                                )
                                if attempt >= max_batch_attempts:
                                    logger.error(
                                        "Adv API: Превышено число попыток fallback для батча %s из-за 429",
                                        i // batch_size + 1,
                                    )
                                    break
                                await asyncio.sleep(wait_seconds)
                                continue
                            logger.error(
                                "Adv API: Ошибка получения статистики (v3 + v2 fallback) "
                                f"для батча {i // batch_size + 1}: {fallback_e.response.status_code} - "
                                f"{fallback_e.response.text[:200]}"
                            )
                            break

                    if e.response.status_code == 400:
                        error_text = e.response.text[:200] if e.response.text else ""
                        if "no companies with correct intervals" in error_text.lower() or "invalid params" in error_text.lower():
                            logger.info(
                                f"Adv API: Нет данных для батча {i // batch_size + 1} за период {date_from} - {date_to}. "
                                f"Это нормально, если кампании не были активны в этот период."
                            )
                            break
                        logger.warning(
                            f"Adv API: Ошибка 400 при получении статистики для батча {i // batch_size + 1}: {error_text}"
                        )
                        break

                    logger.error(
                        f"Adv API: Ошибка при получении статистики для батча {i // batch_size + 1}: "
                        f"{e.response.status_code} - {e.response.text[:200]}"
                    )
                    break

        logger.info(f"Adv API: Всего получено статистики по {len(all_stats)} кампаниям")
        return all_stats

    async def close(self):
        """Закрытие сессий"""
        await self.session.aclose()
        await self.adv_session.aclose()

    async def __aenter__(self):
        """Контекстный менеджер - вход"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Контекстный менеджер - выход"""
        await self.close()
