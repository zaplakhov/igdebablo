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
import logging
import sys
import os
from pathlib import Path
import sqlalchemy as sa
from app.utils.cache import get_cache_client

# Настройка структурированного логирования с structlog
import structlog
from structlog.stdlib import LoggerFactory
from structlog.processors import JSONRenderer, TimeStamper, add_log_level, StackInfoRenderer
from structlog.dev import ConsoleRenderer

log_dir = Path(__file__).parent.parent / "logs"
log_dir.mkdir(exist_ok=True)

# Настройка structlog
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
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

# Создание приложения
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    debug=settings.DEBUG,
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

# Обработчики исключений для добавления CORS заголовков при ошибках
# Важно: порядок имеет значение - более специфичные обработчики должны быть первыми

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Обработчик ошибок валидации запроса с CORS заголовками"""
    origin = request.headers.get("origin")
    # ВСЕГДА добавляем CORS заголовки, если есть origin
    if origin:
        headers = {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        }
    else:
        headers = {}
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
        headers=headers,
    )

@app.exception_handler(ResponseValidationError)
async def response_validation_exception_handler(request: Request, exc: ResponseValidationError):
    """Обработчик ошибок валидации ответа с CORS заголовками"""
    origin = request.headers.get("origin")
    # ВСЕГДА добавляем CORS заголовки, если есть origin
    if origin:
        headers = {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        }
    else:
        headers = {}
    
    logger.error(f"Response validation error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"Ошибка валидации ответа: {str(exc)}"},
        headers=headers,
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Обработчик HTTP исключений FastAPI с CORS заголовками"""
    origin = request.headers.get("origin")
    # ВСЕГДА добавляем CORS заголовки, если есть origin
    if origin:
        headers = {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        }
    else:
        headers = {}
    
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )

@app.exception_handler(StarletteHTTPException)
async def starlette_http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Обработчик HTTP исключений Starlette с CORS заголовками"""
    origin = request.headers.get("origin")
    # ВСЕГДА добавляем CORS заголовки, если есть origin
    if origin:
        headers = {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        }
    else:
        headers = {}
    
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Глобальный обработчик исключений с CORS заголовками"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    # Добавляем CORS заголовки - ВСЕГДА, даже если origin не в списке
    origin = request.headers.get("origin")
    # Разрешаем CORS для всех origins из настроек или для текущего origin
    if origin:
        # Проверяем, есть ли origin в списке разрешенных
        if origin in settings.cors_origins_list:
            headers = {
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Credentials": "true",
                "Access-Control-Allow-Methods": "*",
                "Access-Control-Allow-Headers": "*",
            }
        else:
            # Если origin не в списке, но запрос пришел с origin, все равно добавляем заголовки
            # для отладки (в production это должно быть более строго)
            headers = {
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Credentials": "true",
                "Access-Control-Allow-Methods": "*",
                "Access-Control-Allow-Headers": "*",
            }
    else:
        headers = {}
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"Internal server error: {str(exc)}"},
        headers=headers,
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


# Импорт роутов
from app.api import auth, wb, users, cost_prices, notifications, subscriptions, cron, telegram, analytics

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(wb.router, prefix="/api/wb", tags=["wildberries"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(cost_prices.router, prefix="/api/cost-prices", tags=["cost-prices"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
app.include_router(subscriptions.router, prefix="/api/subscriptions", tags=["subscriptions"])
app.include_router(cron.router, prefix="/api/cron", tags=["cron"])
app.include_router(telegram.router, prefix="/api/telegram", tags=["telegram"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["analytics"])

