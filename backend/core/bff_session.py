from __future__ import annotations
import asyncio
import base64
import hashlib
import time
from typing import Any
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Request
from core.config import settings
from core.logger import logger
from core.oidc_client import fetch_userinfo, refresh_access_token

SESSION_USER_KEY = "bff_user"
SESSION_OIDC_STATE_KEY = "oidc_state"
SESSION_RETURN_TO_KEY = "return_to"
SESSION_ACCESS_EXPIRES_AT_KEY = "bff_access_expires_at"
# Зашифрованный refresh_token (access JWT в cookie не кладем — лимит ~4KB).
SESSION_REFRESH_KEY = "bff_rt"

# Старые ключи с JWT в cookie (ломали Set-Cookie лимитом ~4KB) — чистим при записи.
_LEGACY_TOKEN_KEYS = ("bff_access_token", "bff_refresh_token")

# Начать silent refresh за N секунд до exp access-токена IdP.
_ACCESS_SKEW_SECONDS = 60
# Браузерный потолок на одну cookie; оставляем запас под claims и подпись сессии.
_MAX_ENCRYPTED_REFRESH_CHARS = 2500

_refresh_locks: dict[str, asyncio.Lock] = {}


def _fernet() -> Fernet:
    digest = hashlib.sha256(settings.SESSION_SECRET.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _encrypt_refresh_token(refresh_token: str) -> str | None:
    """Зашифровать refresh_token для cookie; None если не влезает в лимит."""
    try:
        encrypted = _fernet().encrypt(refresh_token.encode("utf-8")).decode("ascii")
    except (ValueError, TypeError, OSError):
        logger.exception("Не удалось зашифровать refresh_token")
        return None
    if len(encrypted) > _MAX_ENCRYPTED_REFRESH_CHARS:
        logger.warning(
            "refresh_token слишком большой для cookie ({} символов) — silent refresh недоступен",
            len(encrypted),
        )
        return None
    return encrypted


def _decrypt_refresh_token(raw: object) -> str | None:
    if not isinstance(raw, str) or not raw:
        return None
    try:
        return _fernet().decrypt(raw.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError):
        logger.warning("Не удалось расшифровать refresh_token из сессии")
        return None


def _lock_for_user(username: str) -> asyncio.Lock:
    lock = _refresh_locks.get(username)
    if lock is None:
        lock = asyncio.Lock()
        _refresh_locks[username] = lock
    return lock


def _parse_expires_in(raw: object, *, default: int = 300) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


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
    refresh_token: str | None = None,
) -> None:
    """Записать claims + TTL access и (опционально) зашифрованный refresh_token."""
    for key in _LEGACY_TOKEN_KEYS:
        request.session.pop(key, None)
    request.session[SESSION_USER_KEY] = user
    if expires_in is not None and expires_in > 0:
        request.session[SESSION_ACCESS_EXPIRES_AT_KEY] = int(time.time()) + int(expires_in)
    else:
        request.session.pop(SESSION_ACCESS_EXPIRES_AT_KEY, None)

    if refresh_token:
        encrypted = _encrypt_refresh_token(refresh_token)
        if encrypted:
            request.session[SESSION_REFRESH_KEY] = encrypted
        else:
            request.session.pop(SESSION_REFRESH_KEY, None)
    else:
        request.session.pop(SESSION_REFRESH_KEY, None)


def clear_session_auth(request: Request) -> None:
    """Сбросить auth-поля BFF-сессии."""
    request.session.pop(SESSION_USER_KEY, None)
    request.session.pop(SESSION_OIDC_STATE_KEY, None)
    request.session.pop(SESSION_RETURN_TO_KEY, None)
    request.session.pop(SESSION_ACCESS_EXPIRES_AT_KEY, None)
    request.session.pop(SESSION_REFRESH_KEY, None)
    for key in _LEGACY_TOKEN_KEYS:
        request.session.pop(key, None)


def _access_still_valid(expires_at: object) -> bool:
    if not isinstance(expires_at, (int, float)):
        return False
    return time.time() + _ACCESS_SKEW_SECONDS < float(expires_at)


async def _silent_refresh(request: Request, user: dict[str, Any]) -> dict[str, Any] | None:
    """Продлить сессию через refresh_token IdP; при отказе — сброс."""
    username = str(user.get("preferred_username") or "").strip() or "unknown"
    async with _lock_for_user(username):
        # Параллельный запрос мог уже обновить TTL, пока мы ждали lock.
        expires_at = request.session.get(SESSION_ACCESS_EXPIRES_AT_KEY)
        if _access_still_valid(expires_at):
            return get_session_user(request) or user

        refresh_token = _decrypt_refresh_token(request.session.get(SESSION_REFRESH_KEY))
        if not refresh_token:
            logger.info("BFF access TTL истек без refresh_token — нужен повторный login")
            clear_session_auth(request)
            return None

        try:
            tokens = await refresh_access_token(refresh_token)
            access_token = tokens.get("access_token")
            if not isinstance(access_token, str) or not access_token:
                raise RuntimeError("OIDC refresh без access_token")
            # Доп. проверка профиля: отключенный аккаунт часто падает и здесь.
            await fetch_userinfo(access_token)
        except RuntimeError as exc:
            logger.info("BFF silent refresh отклонен IdP: {} — сессия сброшена", exc)
            clear_session_auth(request)
            return None

        new_refresh = tokens.get("refresh_token")
        next_refresh = new_refresh if isinstance(new_refresh, str) and new_refresh else refresh_token
        set_bff_auth(
            request,
            user=user,
            expires_in=_parse_expires_in(tokens.get("expires_in")),
            refresh_token=next_refresh,
        )
        logger.info("BFF silent refresh успешен для {}", username)
        return user


async def resolve_session_user(request: Request) -> dict[str, Any] | None:
    """Вернуть пользователя из сессии; при приближении TTL — silent refresh через IdP."""
    user = get_session_user(request)
    if user is None:
        return None

    expires_at = request.session.get(SESSION_ACCESS_EXPIRES_AT_KEY)
    # Сессии без TTL — до истечения cookie SessionMiddleware (типично DEV).
    if expires_at is None:
        return user
    if _access_still_valid(expires_at):
        return user

    return await _silent_refresh(request, user)
