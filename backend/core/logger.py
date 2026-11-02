from __future__ import annotations
from contextlib import suppress
import sys
from loguru import logger

__all__ = ["logger"]


def _configure_stdio_utf8() -> None:
    """Переключить stdout/stderr на UTF-8 (важно для Windows cp1251)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            with suppress(OSError, ValueError, AttributeError):
                reconfigure(encoding="utf-8", errors="replace")


_configure_stdio_utf8()
logger.remove()
logger.add(
    sys.stderr,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    ),
    level="INFO",
    colorize=True,
    enqueue=False,
)
