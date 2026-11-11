from __future__ import annotations
import secrets
from typing import Any
from urllib.parse import urlencode
from core.config import settings
from core.oidc_client import (
    exchange_authorization_code,
    fetch_userinfo,
    get_oidc_discovery,
    oidc_is_configured,
)
from schemas.auth import TokenGenerationRequest


def build_user_claims_from_dev_request(body: TokenGenerationRequest) -> dict[str, Any]:
    """Собрать claims пользователя для DEV BFF-сессии (тот же shape, что у JWT)."""
    claims: dict[str, Any] = {
        "preferred_username": body.preferred_username,
        "fullName": body.full_name,
        "hashSnils": body.hash_snils,
        "access_groups": [{"appRoleName": role} for role in body.roles],
    }
    if body.email:
        claims["email"] = body.email
    if body.personnel_number:
        claims["personnelNumber"] = body.personnel_number
    if body.department_number is not None:
        claims["departmentNumber"] = body.department_number
    return claims


def normalize_oidc_user_claims(raw: dict[str, Any]) -> dict[str, Any]:
    """Привести OIDC/userinfo claims к внутреннему shape (fullName, hashSnils, …)."""
    preferred = raw.get("preferred_username") or raw.get("ad_login") or raw.get("sub")
    if not isinstance(preferred, str) or not preferred.strip():
        raise ValueError("В userinfo нет preferred_username / sub")

    full_name = raw.get("fullName") or raw.get("name") or raw.get("full_name") or ""
    hash_snils = raw.get("hashSnils") or raw.get("hash_snils") or ""
    claims: dict[str, Any] = {
        "preferred_username": preferred.strip(),
        "fullName": full_name if isinstance(full_name, str) else "",
        "hashSnils": hash_snils if isinstance(hash_snils, str) else "",
        "access_groups": raw.get("access_groups") if isinstance(raw.get("access_groups"), list) else [],
    }
    email = raw.get("email")
    if isinstance(email, str) and email.strip():
        claims["email"] = email.strip()
    personnel = raw.get("personnelNumber") or raw.get("personnel_number")
    if isinstance(personnel, str) and personnel.strip():
        claims["personnelNumber"] = personnel.strip()
    department = raw.get("departmentNumber") or raw.get("department_number")
    if isinstance(department, int):
        claims["departmentNumber"] = department
    return claims


async def build_oidc_authorize_url(*, state: str) -> str:
    """Собрать URL редиректа на IdP (Authorization Code)."""
    if not oidc_is_configured():
        raise RuntimeError("OIDC не настроен (CLIENT_ID / SECRET / REDIRECT_URI)")

    discovery = await get_oidc_discovery()
    authorize_url = discovery.get("authorization_endpoint")
    if not isinstance(authorize_url, str) or not authorize_url:
        raise RuntimeError("OIDC discovery без authorization_endpoint")

    scopes = settings.OIDC_SCOPES.strip() or "openid profile email"
    query = urlencode(
        {
            "response_type": "code",
            "client_id": settings.OIDC_CLIENT_ID,
            "redirect_uri": settings.OIDC_REDIRECT_URI,
            "scope": scopes,
            "state": state,
        }
    )
    return f"{authorize_url}?{query}"


def new_oidc_state() -> str:
    """Сгенерировать anti-CSRF state для OIDC."""
    return secrets.token_urlsafe(32)


async def complete_oidc_login(code: str) -> dict[str, Any]:
    """Обменять code; вернуть user + токены для BFF-сессии."""
    tokens = await exchange_authorization_code(code)
    access_token = tokens.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise RuntimeError("В ответе токена нет access_token")
    userinfo = await fetch_userinfo(access_token)
    expires_in_raw = tokens.get("expires_in")
    try:
        expires_in = int(expires_in_raw) if expires_in_raw is not None else 300
    except (TypeError, ValueError):
        expires_in = 300
    refresh = tokens.get("refresh_token")
    return {
        "user": normalize_oidc_user_claims(userinfo),
        "access_token": access_token,
        "refresh_token": refresh if isinstance(refresh, str) else None,
        "expires_in": expires_in,
    }
