from __future__ import annotations
from typing import Any
import httpx
from core.config import settings
from core.logger import logger

_discovery_cache: dict[str, Any] | None = None


def _tls_verify() -> bool | str:
    if settings.CERT_PATH:
        return settings.CERT_PATH
    return True


def oidc_authority() -> str:
    """Вернуть OIDC authority (realm URL)."""
    authority = (settings.OIDC_AUTHORITY or settings.KEYCLOAK_PUBLIC_KEY_URL or "").rstrip("/")
    return authority


def oidc_is_configured() -> bool:
    """Проверить, заданы ли client_id, secret и redirect для OIDC."""
    return bool(
        oidc_authority()
        and settings.OIDC_CLIENT_ID.strip()
        and settings.OIDC_CLIENT_SECRET.strip()
        and settings.OIDC_REDIRECT_URI.strip()
    )


async def get_oidc_discovery() -> dict[str, Any]:
    """Загрузить OpenID Provider Metadata с кэшем в процессе."""
    global _discovery_cache
    if _discovery_cache is not None:
        return _discovery_cache

    authority = oidc_authority()
    if not authority:
        raise RuntimeError("OIDC_AUTHORITY / KEYCLOAK_PUBLIC_KEY_URL не задан")

    url = f"{authority}/.well-known/openid-configuration"
    async with httpx.AsyncClient(timeout=30.0, verify=_tls_verify()) as client:
        response = await client.get(url)
    if response.status_code != 200:
        logger.error("OIDC discovery failed: HTTP {}", response.status_code)
        raise RuntimeError("Не удалось загрузить OIDC discovery")

    data = response.json()
    if not isinstance(data, dict) or "authorization_endpoint" not in data:
        raise RuntimeError("OIDC discovery: некорректный ответ")
    _discovery_cache = data
    return data


async def exchange_authorization_code(code: str) -> dict[str, Any]:
    """Обменять authorization code на токены."""
    discovery = await get_oidc_discovery()
    token_url = discovery.get("token_endpoint")
    if not isinstance(token_url, str) or not token_url:
        raise RuntimeError("OIDC discovery без token_endpoint")

    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.OIDC_REDIRECT_URI,
        "client_id": settings.OIDC_CLIENT_ID,
        "client_secret": settings.OIDC_CLIENT_SECRET,
    }
    async with httpx.AsyncClient(timeout=30.0, verify=_tls_verify()) as client:
        response = await client.post(token_url, data=data)
    if response.status_code != 200:
        logger.error("OIDC token exchange failed: HTTP {} {}", response.status_code, response.text[:300])
        raise RuntimeError("Обмен authorization code не удался")

    payload = response.json()
    if not isinstance(payload, dict) or "access_token" not in payload:
        raise RuntimeError("OIDC token response без access_token")
    return payload


async def fetch_userinfo(access_token: str) -> dict[str, Any]:
    """Получить claims пользователя из userinfo endpoint."""
    discovery = await get_oidc_discovery()
    userinfo_url = discovery.get("userinfo_endpoint")
    if not isinstance(userinfo_url, str) or not userinfo_url:
        raise RuntimeError("OIDC discovery без userinfo_endpoint")

    headers = {"Authorization": f"Bearer {access_token}"}
    async with httpx.AsyncClient(timeout=30.0, verify=_tls_verify()) as client:
        response = await client.get(userinfo_url, headers=headers)
    if response.status_code != 200:
        logger.error("OIDC userinfo failed: HTTP {}", response.status_code)
        raise RuntimeError("Не удалось получить userinfo")

    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("OIDC userinfo: некорректный ответ")
    return payload


async def refresh_access_token(refresh_token: str) -> dict[str, Any]:
    """Обновить access_token по refresh_token (grant_type=refresh_token)."""
    discovery = await get_oidc_discovery()
    token_url = discovery.get("token_endpoint")
    if not isinstance(token_url, str) or not token_url:
        raise RuntimeError("OIDC discovery без token_endpoint")

    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": settings.OIDC_CLIENT_ID,
        "client_secret": settings.OIDC_CLIENT_SECRET,
    }
    async with httpx.AsyncClient(timeout=30.0, verify=_tls_verify()) as client:
        response = await client.post(token_url, data=data)
    if response.status_code != 200:
        logger.warning("OIDC refresh failed: HTTP {} {}", response.status_code, response.text[:300])
        raise RuntimeError("Обновление access_token не удалось")

    payload = response.json()
    if not isinstance(payload, dict) or "access_token" not in payload:
        raise RuntimeError("OIDC refresh response без access_token")
    return payload
