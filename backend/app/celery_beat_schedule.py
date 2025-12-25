"""
Расписание периодических задач Celery Beat
Импортируется в celery_app.py для применения расписания
"""
from celery.schedules import crontab

# Расписание для синхронизации всех активных магазинов
beat_schedule = {
    # Синхронизация всех активных магазинов каждый час
    'sync-all-shops-hourly': {
        'task': 'app.tasks.wb_sync_tasks.sync_all_shops',
        'schedule': crontab(minute=0),  # Каждый час в 0 минут
    },
}

