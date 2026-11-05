from __future__ import annotations
import asyncio
from collections.abc import Sequence
from typing import Any
import httpx
from core.config import settings
from core.logger import logger


def _notify_url(callback_base_url: str) -> str:
    return f"{callback_base_url.rstrip('/')}/v1/notify"


def _headers(token: str = "") -> dict[str, str]:
    headers: dict[str, str] = {"Content-Type": "application/json"}
    secret = (token or settings.AGENT_SHARED_TOKEN).strip()
    if secret:
        headers["X-Agent-Token"] = secret
    return headers


async def post_agent_notify(
    callback_base_url: str,
    payload: dict[str, Any],
    *,
    token: str = "",
    client: httpx.AsyncClient | None = None,
) -> bool:
    """Отправить POST {callback}/v1/notify. True при HTTP 200."""
    url = _notify_url(callback_base_url)
    headers = _headers(token)
    timeout = settings.AGENT_WEBHOOK_TIMEOUT_SECONDS
    try:
        if client is not None:
            response = await client.post(url, json=payload, headers=headers)
        else:
            # trust_env=False: не ходить на LAN-агентов через корпоративный HTTP_PROXY.
            async with httpx.AsyncClient(
                timeout=timeout,
                trust_env=False,
                follow_redirects=False,
            ) as owned:
                response = await owned.post(url, json=payload, headers=headers)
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


async def post_agent_notify_many(
    items: Sequence[tuple[str, dict[str, Any]]],
    *,
    token: str = "",
) -> list[bool]:
    """Параллельно отправить webhook пачками с лимитом AGENT_WEBHOOK_CONCURRENCY."""
    if not items:
        return []
    concurrency = max(1, int(settings.AGENT_WEBHOOK_CONCURRENCY))
    timeout = settings.AGENT_WEBHOOK_TIMEOUT_SECONDS
    sem = asyncio.Semaphore(concurrency)

    async with httpx.AsyncClient(
        timeout=timeout,
        trust_env=False,
        follow_redirects=False,
    ) as client:

        async def one(callback_base_url: str, payload: dict[str, Any]) -> bool:
            async with sem:
                return await post_agent_notify(
                    callback_base_url,
                    payload,
                    token=token,
                    client=client,
                )

        return list(await asyncio.gather(*[one(url, body) for url, body in items]))
