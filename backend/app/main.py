"""
Основное FastAPI приложение
"""
from fastapi import FastAPI, Request, status, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from app.config import settings
from app.utils.security import SecurityConfigError, validate_security_settings
from app.utils.log_redaction import redact_value
import logging
import sys
import os
from pathlib import Path
import sqlalchemy as sa
from app.utils.cache import get_cache_client


def run_security_startup_checks() -> None:
    """Проверяет security настройки на старте приложения. Завершает процесс при нарушении."""
    settings_map = {
        "DEBUG": settings.DEBUG,
        "JWT_SECRET": settings.JWT_SECRET,
        "ENCRYPTION_KEY": settings.ENCRYPTION_KEY,
    }
    validate_security_settings(settings_map)


run_security_startup_checks()


# Настройка структурированного логирования с structlog
import structlog
from structlog.stdlib import LoggerFactory
from structlog.processors import JSONRenderer, TimeStamper, add_log_level, StackInfoRenderer
from structlog.dev import ConsoleRenderer

log_dir = Path(__file__).parent.parent / "logs"
log_dir.mkdir(exist_ok=True)


def _redaction_processor(logger, method_name, event_dict):
    return redact_value(event_dict)


# Настройка structlog
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        _redaction_processor,
        TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        # Используем JSON для production, Console для development
        JSONRenderer() if not settings.DEBUG else ConsoleRenderer(),
    ],
    context_class=dict,
    logger_factory=LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

# Настройка стандартного логирования для совместимости
log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
date_format = '%Y-%m-%d %H:%M:%S'

logging.basicConfig(
    level=logging.INFO,
    format=log_format,
    datefmt=date_format,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_dir / "app.log", encoding='utf-8'),
    ]
)

logger = structlog.get_logger(__name__)
logger.info("Приложение запущено", version=settings.VERSION, debug=settings.DEBUG)

# Инициализация Sentry для мониторинга ошибок (опционально)
try:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
    
    SENTRY_DSN = os.getenv("SENTRY_DSN")
    if SENTRY_DSN:
        sentry_sdk.init(
            dsn=SENTRY_DSN,
            integrations=[
                FastApiIntegration(),
                SqlalchemyIntegration(),
            ],
            traces_sample_rate=0.1,  # 10% транзакций для мониторинга производительности
            environment="production" if not settings.DEBUG else "development",
            release=settings.VERSION,
        )
        logger.info("Sentry инициализирован для мониторинга ошибок")
    else:
        logger.info("Sentry DSN не настроен, мониторинг ошибок отключен")
except ImportError:
    logger.warning("sentry-sdk не установлен, мониторинг ошибок недоступен")
except Exception as e:
    logger.warning(f"Ошибка инициализации Sentry: {e}")

# Инициализация rate limiter
limiter = Limiter(key_func=get_remote_address)

# Создание приложения с расширенной документацией OpenAPI
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="""
## И где бабло? - Аналитика для Wildberries

API для управления данными Wildberries маркетплейса.

### Возможности:
* 📊 **Аналитика продаж** - KPI, выручка, прибыль
* 📦 **Управление товарами** - себестоимость, артикулы
* 🔄 **Синхронизация** - автоматическое обновление данных из WB
* 📈 **Unit-экономика** - детальный анализ по SKU
* 🔔 **Уведомления** - Telegram бот для оповещений

### Аутентификация:
Используется JWT Bearer токен. Получите токен через `/api/auth/login`.
    """,
    debug=settings.DEBUG,
    openapi_tags=[
        {"name": "auth", "description": "Аутентификация и авторизация"},
        {"name": "wildberries", "description": "Управление WB аккаунтами и данными"},
        {"name": "users", "description": "Управление пользователями"},
        {"name": "cost-prices", "description": "Себестоимость товаров"},
        {"name": "analytics", "description": "Аналитика и отчёты"},
        {"name": "notifications", "description": "Уведомления"},
        {"name": "telegram", "description": "Telegram интеграция"},
        {"name": "subscriptions", "description": "Подписки"},
        {"name": "cron", "description": "Фоновые задачи"},
        {"name": "Feature Flags (Admin)", "description": "Управление feature flags (только admin)"},
    ],
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Подключение rate limiter к приложению
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Настройка CORS - важно добавить ПЕРЕД другими middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Middleware для логирования всех запросов (для отладки)
@app.middleware("http")
async def log_requests(request: Request, call_next):
    if request.url.path != "/health":
        logger.info(
            "request_started",
            method=request.method,
            path=request.url.path,
            client=request.client.host if request.client else "unknown",
        )
    response = await call_next(request)
    if request.url.path != "/health":
        logger.info(
            "request_finished",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
        )
    return response

# Обработчики исключений
# Мы полагаемся на CORSMiddleware для заголовков,
# поэтому здесь только форматируем JSON ответы

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Обработчик ошибок валидации запроса"""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )

@app.exception_handler(ResponseValidationError)
async def response_validation_exception_handler(request: Request, exc: ResponseValidationError):
    """Обработчик ошибок валидации ответа"""
    logger.error(f"Response validation error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Response validation error"},
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Обработчик HTTP исключений FastAPI"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )

@app.exception_handler(StarletteHTTPException)
async def starlette_http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Обработчик HTTP исключений Starlette"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Глобальный обработчик исключений"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


@app.get("/")
async def root():
    """Корневой endpoint"""
    return {
        "message": "И где бабло? API",
        "version": settings.VERSION,
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Проверка здоровья приложения"""
    return {"status": "healthy"}


@app.get("/status", tags=["system"])
async def system_status():
    """
    Расширенный статус системы
    
    Возвращает информацию о:
    - Версии API
    - Состоянии БД
    - Состоянии Redis
    - Статистике кэша
    """
    from app.database import engine
    from app.utils.cache import get_cache_stats
    
    status_info = {
        "api_version": settings.VERSION,
        "environment": "development" if settings.DEBUG else "production",
        "database": {"status": "unknown"},
        "cache": {"status": "unknown"},
    }
    
    # Проверка БД
    try:
        with engine.connect() as conn:
            conn.execute(sa.text("SELECT 1"))
        status_info["database"] = {"status": "connected"}
    except Exception as e:
        status_info["database"] = {"status": "error", "message": str(e)}
    
    # Проверка кэша
    try:
        cache_stats = get_cache_stats()
        status_info["cache"] = {
            "status": "connected" if cache_stats.get("redis_connected") else "disconnected",
            **cache_stats
        }
    except Exception as e:
        status_info["cache"] = {"status": "error", "message": str(e)}
    
    return status_info


# Импорт роутов
from app.api import admin_dashboard, auth, wb, users, cost_prices, notifications, subscriptions, cron, telegram, analytics, features, dashboard, settings as settings_api
from app.api.wb.audit import router as wb_audit_router

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(wb.router, prefix="/api/wb", tags=["wildberries"])
app.include_router(wb_audit_router, prefix="/api/v1/wb", tags=["wildberries"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(cost_prices.router, prefix="/api/cost-prices", tags=["cost-prices"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
app.include_router(subscriptions.router, prefix="/api/subscriptions", tags=["subscriptions"])
app.include_router(cron.router, prefix="/api/cron", tags=["cron"])
app.include_router(telegram.router, prefix="/api/telegram", tags=["telegram"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["analytics"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["dashboard"])
app.include_router(settings_api.router, prefix="/api/settings", tags=["settings"])
app.include_router(features.router, prefix="/api/admin/features", tags=["Feature Flags (Admin)"])
app.include_router(admin_dashboard.router, prefix="/api/admin/dashboard", tags=["admin-dashboard"])
