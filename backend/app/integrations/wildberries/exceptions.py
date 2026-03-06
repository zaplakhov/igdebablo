"""
Исключения для интеграции с Wildberries
"""


class WildberriesIntegrationError(Exception):
    """Базовое исключение для интеграции с Wildberries"""

    pass


class WBAPIClientError(WildberriesIntegrationError):
    """Ошибка при вызове API клиента"""

    def __init__(self, message: str, status_code: int = None, details: str = None):
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class WBDataMappingError(WildberriesIntegrationError):
    """Ошибка при маппинге данных"""

    def __init__(self, message: str, raw_data: dict = None):
        self.raw_data = raw_data
        super().__init__(message)


class WBOperationClassificationError(WildberriesIntegrationError):
    """Ошибка при классификации операции"""

    pass


class WBRateLimitError(WBAPIClientError):
    """Превышение лимита запросов к API"""

    def __init__(self, retry_after: int = None):
        self.retry_after = retry_after
        super().__init__(
            "Rate limit exceeded",
            status_code=429,
            details=f"Retry after {retry_after} seconds" if retry_after else None,
        )
