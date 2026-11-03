"""HTTP-клиент для server-push webhook на desktop-агенты."""

from __future__ import annotations
from typing import Any
import httpx
from core.config import settings
from core.logger import logger


async def post_agent_notify(
    callback_base_url: str,
    payload: dict[str, Any],
    *,
    token: str = "",
) -> bool:
    """Отправить POST {callback}/v1/notify. True при HTTP 200."""
    base = callback_base_url.rstrip("/")
    url = f"{base}/v1/notify"
    headers: dict[str, str] = {"Content-Type": "application/json"}
    secret = (token or settings.AGENT_SHARED_TOKEN).strip()
    if secret:
        headers["X-Agent-Token"] = secret
    timeout = settings.AGENT_WEBHOOK_TIMEOUT_SECONDS
    try:
        # trust_env=False: не ходить на LAN-агентов через корпоративный HTTP_PROXY
        # (иначе часто приходит 302 на страницу прокси вместо агента).
        async with httpx.AsyncClient(timeout=timeout, trust_env=False, follow_redirects=False) as client:
            response = await client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        logger.warning("webhook {} недоступен: {}", url, exc)
        return False
    if response.status_code == 200:
        return True
    location = response.headers.get("location", "")
    detail = response.text[:200]
    if location:
        detail = f"Location={location}; {detail}"
    logger.warning("webhook {} ответил HTTP {}: {}", url, response.status_code, detail)
    return False
