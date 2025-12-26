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

    # Инкрементное обновление WB данных ежедневно в 00:00 MSK
    'sync-wb-incremental-daily': {
        'task': 'app.tasks.wb_incremental_sync.sync_wb_incremental_for_all_accounts',
        'schedule': crontab(hour=21, minute=0),  # 00:00 MSK (UTC+3)
    },

    # Проверка корректирующих операций каждые 6 часов (04:00, 10:00, 16:00, 22:00 MSK)
    'sync-wb-check-corrections-6h': {
        'task': 'app.tasks.wb_incremental_sync.check_corrections_for_all_accounts',
        'schedule': crontab(hour='*/6'),  # Каждые 6 часов по UTC
    },
}

