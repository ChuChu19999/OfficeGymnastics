from __future__ import annotations
import time
from typing import Any
from fastapi import Request
from core.logger import logger

SESSION_USER_KEY = "bff_user"
SESSION_OIDC_STATE_KEY = "oidc_state"
SESSION_RETURN_TO_KEY = "return_to"
SESSION_ACCESS_EXPIRES_AT_KEY = "bff_access_expires_at"

# Старые ключи с JWT в cookie (ломали Set-Cookie лимитом ~4KB) — чистим при записи.
_LEGACY_TOKEN_KEYS = ("bff_access_token", "bff_refresh_token")

# Считать сессию истекшей за N секунд до exp access-токена IdP.
_ACCESS_SKEW_SECONDS = 60


def get_session_user(request: Request) -> dict[str, Any] | None:
    """Вернуть пользователя из BFF-сессии без проверки TTL (сырое чтение)."""
    raw = request.session.get(SESSION_USER_KEY)
    if not isinstance(raw, dict):
        return None
    username = raw.get("preferred_username")
    if not isinstance(username, str) or not username.strip():
        return None
    return raw


def set_bff_auth(
    request: Request,
    *,
    user: dict[str, Any],
    expires_in: int | None = None,
) -> None:
    """Записать claims + TTL. JWT в cookie не кладем — иначе браузер отбрасывает Set-Cookie."""
    for key in _LEGACY_TOKEN_KEYS:
        request.session.pop(key, None)
    request.session[SESSION_USER_KEY] = user
    if expires_in is not None and expires_in > 0:
        request.session[SESSION_ACCESS_EXPIRES_AT_KEY] = int(time.time()) + int(expires_in)
    else:
        request.session.pop(SESSION_ACCESS_EXPIRES_AT_KEY, None)


def clear_session_auth(request: Request) -> None:
    """Сбросить auth-поля BFF-сессии."""
    request.session.pop(SESSION_USER_KEY, None)
    request.session.pop(SESSION_OIDC_STATE_KEY, None)
    request.session.pop(SESSION_RETURN_TO_KEY, None)
    request.session.pop(SESSION_ACCESS_EXPIRES_AT_KEY, None)
    for key in _LEGACY_TOKEN_KEYS:
        request.session.pop(key, None)


def _access_still_valid(expires_at: object) -> bool:
    if not isinstance(expires_at, (int, float)):
        return False
    return time.time() + _ACCESS_SKEW_SECONDS < float(expires_at)


async def resolve_session_user(request: Request) -> dict[str, Any] | None:
    """Вернуть пользователя из сессии; при истечении TTL — сброс (повторный OIDC login)."""
    user = get_session_user(request)
    if user is None:
        return None

    expires_at = request.session.get(SESSION_ACCESS_EXPIRES_AT_KEY)
    # Сессии без TTL — до истечения cookie SessionMiddleware.
    if expires_at is None:
        return user
    if _access_still_valid(expires_at):
        return user

    logger.info("BFF access TTL истек — сессия сброшена, нужен повторный login")
    clear_session_auth(request)
    return None
