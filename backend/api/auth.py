from __future__ import annotations
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from core.bff_session import (
    SESSION_OIDC_STATE_KEY,
    SESSION_RETURN_TO_KEY,
    clear_session_auth,
    set_bff_auth,
)
from core.config import settings
from core.oidc_client import oidc_is_configured
from schemas.auth import DevLoginResponse, TokenGenerationRequest, TokenGenerationResponse
from services.auth_bff import (
    build_oidc_authorize_url,
    build_user_claims_from_dev_request,
    complete_oidc_login,
    new_oidc_state,
)
from services.auth_token import generate_self_signed_token

router = APIRouter(prefix="/auth", tags=["auth"])

_SAFE_RETURN_DEFAULT = "/"


def _safe_return_to(value: str | None) -> str:
    """Разрешить только относительный путь или http(s) URL без javascript:."""
    if not value:
        return _SAFE_RETURN_DEFAULT
    trimmed = value.strip()
    if not trimmed:
        return _SAFE_RETURN_DEFAULT
    if trimmed.startswith("/") and not trimmed.startswith("//"):
        return trimmed
    if trimmed.startswith("http://") or trimmed.startswith("https://"):
        return trimmed
    return _SAFE_RETURN_DEFAULT


@router.get(
    "/login",
    summary="Начать OIDC-вход (BFF)",
    description="Редирект на Keycloak Authorization Code. return_to — куда вернуть после callback.",
    responses={302: {"description": "Redirect на IdP"}, 503: {"description": "OIDC не настроен"}},
)
async def oidc_login(request: Request, return_to: str | None = None) -> RedirectResponse:
    if not oidc_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OIDC не настроен: задайте OIDC_CLIENT_ID, OIDC_CLIENT_SECRET, OIDC_REDIRECT_URI",
        )
    state = new_oidc_state()
    request.session[SESSION_OIDC_STATE_KEY] = state
    request.session[SESSION_RETURN_TO_KEY] = _safe_return_to(return_to)
    try:
        authorize_url = await build_oidc_authorize_url(state=state)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    return RedirectResponse(url=authorize_url, status_code=status.HTTP_302_FOUND)


@router.get(
    "/callback",
    summary="OIDC callback (BFF)",
    description=(
        "Обмен code на токены, запись claims + зашифрованного refresh_token в cookie-сессию, "
        "редирект на return_to. Дальше TTL access продлевается silent refresh без повторного входа."
    ),
    responses={302: {"description": "Redirect в SPA"}, 400: {"description": "Ошибка OIDC"}},
)
async def oidc_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    if error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"OIDC error: {error}")
    if not code or not state:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нет code или state")

    expected_state = request.session.get(SESSION_OIDC_STATE_KEY)
    if not expected_state or state != expected_state:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Неверный OIDC state")

    return_to = _safe_return_to(
        request.session.get(SESSION_RETURN_TO_KEY)
        if isinstance(request.session.get(SESSION_RETURN_TO_KEY), str)
        else None
    )
    request.session.pop(SESSION_OIDC_STATE_KEY, None)
    request.session.pop(SESSION_RETURN_TO_KEY, None)

    try:
        payload = await complete_oidc_login(code)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    refresh_token = payload.get("refresh_token")
    set_bff_auth(
        request,
        user=payload["user"],
        expires_in=payload.get("expires_in"),
        refresh_token=refresh_token if isinstance(refresh_token, str) else None,
    )
    return RedirectResponse(url=return_to, status_code=status.HTTP_302_FOUND)


@router.post(
    "/logout",
    summary="Выйти из BFF-сессии",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def logout(request: Request) -> None:
    clear_session_auth(request)


@router.post(
    "/dev-login",
    response_model=DevLoginResponse,
    summary="DEV: создать BFF-сессию без OIDC",
    description="Только при DEBUG=true. Пишет ту же cookie-сессию, что и OIDC callback.",
    responses={
        200: {"description": "Сессия создана"},
        404: {"description": "Not Found (не DEBUG)"},
    },
)
async def dev_login(request: Request, body: TokenGenerationRequest) -> DevLoginResponse:
    if not settings.DEBUG:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    set_bff_auth(
        request,
        user=build_user_claims_from_dev_request(body),
        expires_in=body.expires_in_seconds,
    )
    return DevLoginResponse()


@router.post(
    "/generate-token/",
    response_model=TokenGenerationResponse,
    summary="Выпуск самописного JWT для локальной разработки",
    description=(
        "Генерирует HS256 access_token (ручные проверки API). "
        "Для SPA в DEV используйте POST /api/v1/auth/dev-login (BFF-сессия)."
    ),
    responses={
        200: {
            "description": "Токен успешно сгенерирован",
            "content": {"application/json": {"example": {"access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."}}},
        },
        404: {"description": "Not Found"},
    },
)
async def generate_token(body: TokenGenerationRequest) -> TokenGenerationResponse:
    if not settings.DEBUG:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    return TokenGenerationResponse(access_token=generate_self_signed_token(body))
