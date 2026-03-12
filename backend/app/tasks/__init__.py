"""
Celery задачи
"""

try:
    from app.celery_app import celery_app
except ImportError:
    celery_app = None

if celery_app:
    from app.tasks.seller_safety_alerts import (
        seller_safety_daily_digest,
        seller_safety_fast_pass,
        seller_safety_post_sync_eval,
    )
    from app.tasks.wb_history_sync import sync_wb_full_history_impl
    sync_wb_full_history = celery_app.task(
        bind=True,
        max_retries=3,
        default_retry_delay=60
    )(sync_wb_full_history_impl)
else:
    def seller_safety_fast_pass(*args, **kwargs):
        pass

    def seller_safety_post_sync_eval(*args, **kwargs):
        pass

    def seller_safety_daily_digest(*args, **kwargs):
        pass

    def sync_wb_full_history(*args, **kwargs):
        pass


