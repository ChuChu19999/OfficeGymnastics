from __future__ import annotations
import time
from fastapi import HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
import requests
from starlette.concurrency import run_in_threadpool
from core.bff_session import resolve_session_user
from core.config import settings
from core.current_user import set_current_user
from core.logger import logger

security_optional = HTTPBearer(auto_error=False)
_PUBLIC_KEY_CACHE_TTL = 3600
_public_key_cache: str | None = None
_public_key_cache_expires_at: float | None = None


def _unauthorized_exception(detail: str = "Not authenticated") -> HTTPException:
    """Собрать HTTP 401 с заголовком WWW-Authenticate."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_public_key() -> str:
    """Получить публичный ключ Keycloak с кэшированием и TTL.

    HTTP — через requests в thread pool: httpx для этого endpoint не подходит.
    """
    global _public_key_cache, _public_key_cache_expires_at

    current_time = time.time()

    if (
        _public_key_cache is not None
        and _public_key_cache_expires_at is not None
        and current_time < _public_key_cache_expires_at
    ):
        return _public_key_cache

    try:
        verify_cert = settings.CERT_PATH if settings.CERT_PATH and settings.CERT_PATH != "" else True

        response = await run_in_threadpool(
            lambda: requests.get(settings.KEYCLOAK_PUBLIC_KEY_URL, verify=verify_cert, timeout=30.0)
        )

        if response.status_code != 200:
            logger.error("Failed to retrieve public key")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Failed to retrieve public key",
            )

        public_key = response.json().get("public_key")
        if not public_key:
            logger.error("Public key is missing")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Public key is missing",
            )

        logger.info("Public key retrieved successfully")
        _public_key_cache = public_key
        _public_key_cache_expires_at = current_time + _PUBLIC_KEY_CACHE_TTL
        return public_key

    except requests.exceptions.RequestException as e:
        logger.error("Request failed: {}", e)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Request failed") from e


def _decode_self_signed_token(token: str) -> dict | None:
    """Проверить самописный HS256 JWT (DEV)."""
    if not settings.DEBUG:
        return None
    if not settings.JWT_SELF_SIGNED_SECRET or not settings.JWT_SELF_SIGNED_ISSUER:
        return None
    try:
        return jwt.decode(
            token,
            settings.JWT_SELF_SIGNED_SECRET,
            algorithms=["HS256"],
            issuer=settings.JWT_SELF_SIGNED_ISSUER,
            options={"verify_aud": False},
        )
    except jwt.InvalidTokenError:
        return None


async def _decode_keycloak_token(token: str) -> dict | None:
    """Проверить JWT Keycloak (PROD), включая exp."""
    try:
        public_key = await get_public_key()
        pem = (
            public_key
            if "BEGIN PUBLIC KEY" in public_key
            else f"-----BEGIN PUBLIC KEY-----\n{public_key}\n-----END PUBLIC KEY-----"
        )
        return jwt.decode(
            token,
            pem,
            algorithms=["RS256"],
            options={"verify_aud": False, "verify_exp": True},
        )
    except jwt.ExpiredSignatureError:
        logger.warning("Keycloak access_token истек")
        return None
    except (jwt.InvalidTokenError, HTTPException, AttributeError, KeyError, TypeError, ValueError):
        return None


async def decode_access_token(token: str) -> dict:
    """Расшифровать access token."""
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg")
    except jwt.InvalidTokenError as e:
        logger.warning("Invalid token header: {}", e)
        raise _unauthorized_exception("Invalid token") from e

    decoded_token: dict | None = None
    if alg == "HS256":
        decoded_token = _decode_self_signed_token(token)
    elif alg == "RS256":
        decoded_token = await _decode_keycloak_token(token)
    else:
        decoded_token = _decode_self_signed_token(token)
        if decoded_token is None:
            decoded_token = await _decode_keycloak_token(token)

    if decoded_token is None:
        logger.warning("Token validation failed for alg={}", alg)
        raise _unauthorized_exception("Invalid token")

    username = decoded_token.get("preferred_username")
    if not username:
        logger.warning("Username is missing in the token")
        raise _unauthorized_exception("Username is missing in the token")

    return decoded_token


async def verify_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(security_optional),
) -> dict:
    """Проверить BFF-сессию (с refresh) или JWT из Authorization."""
    session_user = await resolve_session_user(request)
    if session_user is not None:
        return session_user

    if credentials and credentials.credentials:
        return await decode_access_token(credentials.credentials)

    logger.warning("BFF session and Authorization header are missing")
    raise _unauthorized_exception("Not authenticated")


async def verify_token_header_or_query(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(security_optional),
) -> dict:
    """Проверить BFF-сессию, Authorization или (DEBUG) query access_token."""
    session_user = await resolve_session_user(request)
    if session_user is not None:
        return session_user

    if credentials and credentials.credentials:
        return await decode_access_token(credentials.credentials)

    if settings.DEBUG:
        query_token = request.query_params.get("access_token")
        if query_token:
            return await decode_access_token(query_token)

    logger.warning("BFF session and Authorization header are missing")
    raise _unauthorized_exception("Not authenticated")


async def get_current_user(decoded_token: dict = Security(verify_token)) -> dict:
    """Вернуть данные текущего пользователя из сессии или токена."""
    full_name = decoded_token.get("fullName") or ""
    hsnils = decoded_token.get("hashSnils") or ""
    if full_name and hsnils:
        set_current_user(full_name, hsnils)
    return decoded_token
