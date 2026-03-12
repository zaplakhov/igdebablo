"""Конфигурация Celery для асинхронных задач."""

try:
    from celery import Celery

    from app.config import settings

    TASK_MODULES = [
        "app.tasks.wb_sync_tasks",
        "app.tasks.wb_history_sync",
        "app.tasks.wb_period_sync",
        "app.tasks.wb_incremental_sync",
        "app.tasks.seller_safety_alerts",
    ]

    celery_app = Celery(
        "igdebablo",
        broker=settings.REDIS_URL,
        backend=settings.REDIS_URL,
        include=TASK_MODULES,
    )

    import app.tasks.seller_safety_alerts  # noqa: F401
    import app.tasks.wb_history_sync  # noqa: F401
    import app.tasks.wb_incremental_sync  # noqa: F401
    import app.tasks.wb_period_sync  # noqa: F401

    try:
        from app.celery_beat_schedule import beat_schedule

        celery_app.conf.beat_schedule = beat_schedule
        celery_app.conf.timezone = "UTC"
    except ImportError:
        celery_app.conf.beat_schedule = {}
        celery_app.conf.timezone = "UTC"

except ImportError:
    celery_app = None
