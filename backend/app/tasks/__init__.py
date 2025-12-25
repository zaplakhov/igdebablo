"""
Celery задачи
"""

# Импортируем Celery только если доступен
try:
    from app.celery_app import celery_app
    if celery_app:
        # Декорируем задачи только если Celery доступен
        from app.tasks.wb_history_sync import sync_wb_full_history
        sync_wb_full_history_task = celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
    else:
        # Заглушки для декораторов
        def sync_wb_full_history_task(func):
            return func
except ImportError:
    # Если Celery не установлен, используем заглушки
    def sync_wb_full_history_task(func):
        return func



