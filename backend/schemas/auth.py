from __future__ import annotations
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TokenGenerationRequest(BaseModel):
    """Запрос на выпуск самописного JWT для локальной разработки."""

    model_config = ConfigDict(extra="forbid")

    preferred_username: str = Field(..., min_length=1, description="AD-логин / preferred_username")
    full_name: str = Field(..., min_length=1, description="ФИО")
    email: str | None = Field(None, max_length=255, description="Email")
    hash_snils: str = Field(..., min_length=1, description="Хэш СНИЛС (hashSnils)")
    roles: list[str] = Field(
        default_factory=lambda: ["admin"],
        description="Роли приложения (appRoleName)",
    )
    personnel_number: str | None = Field(None, max_length=64)
    department_number: int | None = None
    expires_in_seconds: int = Field(28800, ge=60, le=86400 * 7, description="Срок жизни токена")

    @field_validator("preferred_username", "full_name", "hash_snils", mode="before")
    @classmethod
    def _strip_required(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("roles", mode="before")
    @classmethod
    def _strip_roles(cls, value: object) -> object:
        if isinstance(value, list):
            return [item.strip() if isinstance(item, str) else item for item in value]
        return value


class TokenGenerationResponse(BaseModel):
    """Ответ с самописным access_token."""

    access_token: str


class DevLoginResponse(BaseModel):
    """Ответ DEV BFF-логина."""

    ok: bool = True
