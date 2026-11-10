from __future__ import annotations
from fastapi import APIRouter, HTTPException, status
from core.config import settings
from schemas.auth import TokenGenerationRequest, TokenGenerationResponse
from services.auth_token import generate_self_signed_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/generate-token/",
    response_model=TokenGenerationResponse,
    summary="Выпуск самописного JWT для локальной разработки",
    description=(
        "Генерирует HS256 access_token. "
        "Предназначен для локальной разработки через незащищённый DEV-роут APISIX. "
        "В продуктивном окружении с session cookie этот эндпоинт не используется клиентом."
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
