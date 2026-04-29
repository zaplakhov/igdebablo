"""Конфигурация Celery для асинхронных задач."""

try:
    from celery import Celery
    from kombu import Queue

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

    celery_app.conf.task_default_queue = "default"
    celery_app.conf.task_queues = (
        Queue("default"),
        Queue("wb_full_history"),
        Queue("wb_incremental"),
        Queue("wb_corrections"),
        Queue("seller_safety"),
    )
    celery_app.conf.task_routes = {
        "app.tasks.wb_history_sync.sync_wb_full_history": {"queue": "wb_full_history"},
        "app.tasks.wb_incremental_sync.sync_wb_incremental": {"queue": "wb_incremental"},
        "app.tasks.wb_incremental_sync.sync_wb_check_corrections": {"queue": "wb_corrections"},
        "app.tasks.seller_safety_alerts.seller_safety_fast_pass": {"queue": "seller_safety"},
        "app.tasks.seller_safety_alerts.seller_safety_post_sync_eval": {"queue": "seller_safety"},
        "app.tasks.seller_safety_alerts.seller_safety_daily_digest": {"queue": "seller_safety"},
    }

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
