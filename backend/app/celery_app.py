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
        include=["app.tasks.wb_sync_tasks"]
    )

    # Конфигурация Celery
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_time_limit=30 * 60,  # 30 минут максимум на задачу
        task_soft_time_limit=25 * 60,  # 25 минут мягкий лимит
        worker_prefetch_multiplier=1,
        worker_max_tasks_per_child=50,
    )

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
    # Если Celery не установлен, создаем заглушку
    celery_app = None

