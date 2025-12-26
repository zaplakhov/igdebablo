"""
Celery задачи
"""

try:
    from app.celery_app import celery_app
except ImportError:
    celery_app = None

if celery_app:
    from app.tasks.wb_history_sync import sync_wb_full_history_impl
    sync_wb_full_history = celery_app.task(
        bind=True,
        max_retries=3,
        default_retry_delay=60
    )(sync_wb_full_history_impl)
else:
    def sync_wb_full_history(*args, **kwargs):
        pass



