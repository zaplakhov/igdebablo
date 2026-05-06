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
    FINANCE_API_URL = "https://finance-api.wildberries.ru"
    # URL для рекламного API
    ADV_API_URL = "https://advert-api.wildberries.ru"
    DEFAULT_SCOPE_INTERVALS = {
        "stats": 2.0,
        "adv": 2.0,
        "finance": 60.0,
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
        self.finance_session = httpx.AsyncClient(
            base_url=self.FINANCE_API_URL,
            headers={"Authorization": api_key},
            timeout=timeout,
            follow_redirects=True,
            verify=tls_context,
        )
        self._next_allowed_at = {
            "stats": 0.0,
            "adv": 0.0,
            "finance": 0.0,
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
            # Для тестовых токенов common-api ping может быть недоступен,
            # поэтому проверяем минимальным запросом к Finance API.
            try:
                from datetime import date, timedelta
                date_to = date.today().isoformat()
                date_from = (date.today() - timedelta(days=1)).isoformat()
                await self.get_finance_sales_report_page(date_from, date_to, limit=1, rrd_id=0)
                return {"status": "ok", "test": True}
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (401, 403):
                    raise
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
        Для PnL используется только Finance API.
        """
        import logging
        logger = logging.getLogger(__name__)

        logger.info(f"WB API: Получение финансовых строк через Finance API для {date_from} - {date_to}")
        return await self.get_sales_from_finance_report(date_from, date_to)

    async def get_finance_sales_report_page(
        self,
        date_from: str,
        date_to: str,
        *,
        limit: int = 100000,
        rrd_id: int = 0,
        period: str = "daily",
        fields: Optional[List[str]] = None,
    ) -> List[Dict]:
        """Получение одной страницы детализации отчета реализации Finance API."""
        payload: Dict[str, object] = {
            "dateFrom": date_from,
            "dateTo": date_to,
            "limit": limit,
            "rrdId": rrd_id,
            "period": period,
        }
        if fields:
            payload["fields"] = fields

        response = await self._request_with_rate_limit(
            self.finance_session,
            "finance",
            "POST",
            "/api/finance/v1/sales-reports/detailed",
            json=payload,
        )
        if response.status_code == 204 or not response.content:
            return []
        if response.status_code in (401, 403) and "token scope not allowed" in response.text.lower():
            raise httpx.HTTPStatusError(
                "WB Finance API: у токена нет доступа к финансовым отчётам. "
                "Подключите токен Wildberries с категорией 'Финансы'.",
                request=response.request,
                response=response,
            )
        response.raise_for_status()
        data = response.json()
        return data if isinstance(data, list) else data.get("data", [])

    async def get_finance_sales_report(
        self,
        date_from: str,
        date_to: str,
        *,
        limit: int = 100000,
        period: str = "daily",
        fields: Optional[List[str]] = None,
    ) -> List[Dict]:
        """Получение всех страниц детализации отчета реализации Finance API."""
        all_rows: List[Dict] = []
        rrd_id = 0

        while True:
            page = await self.get_finance_sales_report_page(
                date_from,
                date_to,
                limit=limit,
                rrd_id=rrd_id,
                period=period,
                fields=fields,
            )
            if not page:
                break
            all_rows.extend(page)
            if len(page) < limit:
                break
            next_rrd_id = page[-1].get("rrdId") or page[-1].get("rrd_id")
            if not next_rrd_id or int(next_rrd_id) == int(rrd_id):
                break
            rrd_id = int(next_rrd_id)

        return all_rows

    async def get_sales_from_finance_report(self, date_from: str, date_to: str) -> List[Dict]:
        """Совместимый формат продаж на базе Finance API для legacy-вызовов."""
        from app.services.wb_finance_ledger import normalize_finance_report_row

        rows = await self.get_finance_sales_report(date_from, date_to)
        sales: List[Dict] = []
        for row in rows:
            normalized = normalize_finance_report_row(row)
            sales.append({
                "nmId": normalized["nm_id"],
                "supplierArticle": normalized["sku"],
                "date": normalized["sale_dt"].isoformat(),
                "priceWithDisc": normalized["price"],
                "quantity": normalized["quantity"],
                "commissionAmount": normalized["commission"],
                "forPay": normalized["for_pay_amount"],
                "deliveryRub": normalized["logistics"],
                "storageFee": normalized["storage_fee"],
                "penalty": normalized["penalty"],
                "acquiringFee": normalized["acquiring_fee"],
                "supplierPromo": normalized["advertising"],
                "cashbackCommissionChange": normalized["cashback_commission_change"],
                "category": normalized["category"],
                "brand": normalized["brand"],
                "deliveryType": normalized["delivery_type"],
                "doc_type_name": normalized["document_type"],
                "supplier_oper_name": normalized["payment_reason"],
                "expenseTypes": normalized["expense_types"],
                "odid": normalized["wb_rrd_id"],
                "srid": normalized["srid"],
                "wb_rrd_id": normalized["wb_rrd_id"],
                "sourceApi": normalized["source_api"],
            })
        return sales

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
        """Deprecated wrapper: возвращает совместимый формат продаж из Finance API."""
        return await self.get_sales_from_finance_report(date_from, date_to)

    async def get_report_detail_by_period(
        self, date_from: str, date_to: str, limit: int = 100, rrdid: int = 0
    ) -> List[Dict]:
        """Deprecated wrapper: возвращает строки Finance API через старое имя метода."""
        return await self.get_finance_sales_report(date_from, date_to, limit=limit)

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
        await self.finance_session.aclose()

    async def __aenter__(self):
        """Контекстный менеджер - вход"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Контекстный менеджер - выход"""
        await self.close()
