from __future__ import annotations
import jwt
import pendulum
from core.config import settings
from schemas.auth import TokenGenerationRequest


def generate_self_signed_token(request: TokenGenerationRequest) -> str:
    """Собрать HS256 JWT для локальной разработки (схема SelfSigned)."""
    now = pendulum.now()
    payload: dict = {
        "iss": settings.JWT_SELF_SIGNED_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int(now.add(seconds=request.expires_in_seconds).timestamp()),
        "sub": request.preferred_username,
        "preferred_username": request.preferred_username,
        "fullName": request.full_name,
        "hashSnils": request.hash_snils,
        "access_groups": [{"appRoleName": role} for role in request.roles],
    }
    if request.email:
        payload["email"] = request.email
    if request.personnel_number:
        payload["personnelNumber"] = request.personnel_number
    if request.department_number is not None:
        payload["departmentNumber"] = request.department_number

    return jwt.encode(
        payload,
        settings.JWT_SELF_SIGNED_SECRET,
        algorithm="HS256",
    )
