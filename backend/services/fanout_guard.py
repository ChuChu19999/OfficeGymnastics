from __future__ import annotations
import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar
from core.logger import logger

T = TypeVar("T")

_lock: asyncio.Lock | None = None


def _fanout_lock() -> asyncio.Lock:
    global _lock
    if _lock is None:
        _lock = asyncio.Lock()
    return _lock


async def run_fanout_exclusive(
    action: Callable[[], Awaitable[T]],
    *,
    wait: bool,
    label: str,
) -> T | None:
    """Выполнить fan-out под блокировкой.

    wait=True — ждать свободного слота (срочная рассылка).
    wait=False — если занято, пропустить и вернуть None (schedule tick).
    """
    lock = _fanout_lock()
    if not wait and lock.locked():
        logger.info("fan-out skip {}: предыдущая рассылка ещё идёт", label)
        return None
    async with lock:
        return await action()
