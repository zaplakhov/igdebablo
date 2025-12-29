"""
Конфигурация Celery для асинхронных задач
"""
try:
    from celery import Celery
    from app.config import settings

    # Создаем экземпляр Celery
    celery_app = Celery(
        "igdebablo",
        broker=settings.REDIS_URL,
        backend=settings.REDIS_URL,
        include=["app.tasks.wb_sync_tasks", "app.tasks.wb_history_sync", "app.tasks.wb_period_sync", "app.tasks.wb_incremental_sync"]
    )

    # Импортируем модули задач для регистрации
    import app.tasks.wb_history_sync
    import app.tasks.wb_period_sync
    import app.tasks.wb_incremental_sync

    # Импортируем расписание для Celery Beat
    try:
        from app.celery_beat_schedule import beat_schedule
        celery_app.conf.beat_schedule = beat_schedule
        celery_app.conf.timezone = 'UTC'
    except ImportError:
        # Если модуль расписания не найден, используем пустое расписание
        celery_app.conf.beat_schedule = {}
        celery_app.conf.timezone = 'UTC'
    except ImportError:
        # Если модуль расписания не найден, используем пустое расписание
        celery_app.conf.beat_schedule = {}
        celery_app.conf.timezone = 'UTC'

except ImportError:
    # Если Celery не установлен, создаем заглушку
    celery_app = None

