"""Celery entrypoints для seller-safety runtime."""

from __future__ import annotations

import asyncio
import logging

from celery import shared_task

from app.services.cron_service import CronService

logger = logging.getLogger(__name__)


@shared_task(name="app.tasks.seller_safety_alerts.seller_safety_fast_pass")
def seller_safety_fast_pass(user_id: int | None = None) -> dict[str, int]:
    """Плановый fast-pass evaluation по всем или одному пользователю."""
    result = asyncio.run(CronService.run_seller_safety_fast_pass(user_id=user_id))
    logger.info("seller_safety_fast_pass completed: %s", result)
    return result


@shared_task(name="app.tasks.seller_safety_alerts.seller_safety_post_sync_eval")
def seller_safety_post_sync_eval(user_id: int, wb_account_id: int | None = None) -> dict[str, int | None]:
    """Post-sync fast-pass после обновления WB-данных."""
    result = asyncio.run(CronService.run_seller_safety_fast_pass(user_id=user_id, wb_account_id=wb_account_id))
    payload = {"user_id": user_id, "wb_account_id": wb_account_id, **result}
    logger.info("seller_safety_post_sync_eval completed: %s", payload)
    return payload


@shared_task(name="app.tasks.seller_safety_alerts.seller_safety_daily_digest")
def seller_safety_daily_digest(user_id: int | None = None) -> dict[str, int]:
    """Плановая daily digest-сводка по seller-safety журналу."""
    result = asyncio.run(CronService.run_seller_safety_daily_digest(user_id=user_id))
    logger.info("seller_safety_daily_digest completed: %s", result)
    return result
