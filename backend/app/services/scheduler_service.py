"""Optional lightweight periodic scheduler (runs only when ENABLE_SCHEDULER=true)."""
import asyncio
import logging

from app.config import settings
from app.database import SessionLocal
from app.services import analytics_service, intelligence_service

logger = logging.getLogger("affiliate_radar.scheduler")


async def run_periodic_jobs() -> None:
    interval = max(1, settings.SCHEDULER_INTERVAL_MINUTES) * 60
    logger.info("Background scheduler enabled (interval=%d min).", settings.SCHEDULER_INTERVAL_MINUTES)
    while True:
        await asyncio.sleep(interval)
        try:
            with SessionLocal() as db:
                analytics_service.recalculate_scores(db)
                intelligence_service.check_and_generate_alerts(db)
            logger.info("Scheduled score recalculation & alert check completed.")
        except Exception as exc:  # noqa: BLE001
            logger.error("Scheduled job error: %s", exc)
