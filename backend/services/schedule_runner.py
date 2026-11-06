from __future__ import annotations
import asyncio
from core.config import settings
from core.database import AsyncSessionLocal
from core.logger import logger
from services import notifications as svc


async def schedule_loop(stop: asyncio.Event) -> None:
    """Каждые SCHEDULE_TICK_INTERVAL_SECONDS — tick; раз в сутки — чистка доставок."""
    interval = max(5, int(settings.SCHEDULE_TICK_INTERVAL_SECONDS))
    last_purge_day: str | None = None
    logger.info("schedule loop started, interval={}s", interval)
    while not stop.is_set():
        try:
            async with AsyncSessionLocal() as session:
                await svc.ack_expired_open_deliveries(session)
                await svc.run_schedule_tick(session)
                today = svc.now_local().date().isoformat()
                if last_purge_day != today:
                    deleted = await svc.purge_old_deliveries(session)
                    last_purge_day = today
                    if deleted == 0:
                        logger.info("delivery purge: за {} новых удалений нет", today)
                await session.commit()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("schedule tick failed: {}", exc)
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except TimeoutError:
            continue
    logger.info("schedule loop stopped")
