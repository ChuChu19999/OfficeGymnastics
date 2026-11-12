from __future__ import annotations
import httpx
from core.config import settings
from core.logger import logger

_hr_client: httpx.AsyncClient | None = None


def _tls_verify() -> bool | str:
    if settings.CERT_PATH:
        return settings.CERT_PATH
    # Внутренний HR без доверенного CA — проверка TLS отключена осознанно.
    return False


def init_hr_client() -> None:
    """Создать переиспользуемый HTTP-клиент для HR API."""
    global _hr_client
    if _hr_client is not None:
        return
    _hr_client = httpx.AsyncClient(
        verify=_tls_verify(),
        timeout=15.0,
        limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
    )


def get_hr_client() -> httpx.AsyncClient:
    """Вернуть уже созданный HR-клиент."""
    if _hr_client is None:
        raise RuntimeError("HR HTTP-клиент не инициализирован. Вызовите init_hr_client() при старте.")
    return _hr_client


async def close_all_clients() -> None:
    """Закрыть все HTTP-клиенты при остановке приложения."""
    global _hr_client
    if _hr_client is not None:
        await _hr_client.aclose()
        _hr_client = None
        logger.info("HR клиент закрыт")
