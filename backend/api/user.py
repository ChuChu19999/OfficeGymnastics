from __future__ import annotations
from fastapi import APIRouter
from core.auth_decorators import IsAuthenticated
from core.deps import CurrentUser
from schemas.user import UserResponse
from services.user import build_user_response_from_token

_ = IsAuthenticated  # для # @IsAuthenticated (как в Laborant)

router = APIRouter(tags=["user"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Текущий пользователь",
    description=(
        "Вернуть поля текущего пользователя из JWT Keycloak "
        "(fullName, preferred_username, email, personnelNumber и др.)."
    ),
    responses={
        200: {
            "description": "Данные из токена",
            "content": {
                "application/json": {
                    "example": {
                        "hsnils": "e1cee128188b77f382eec32ca80494e6",
                        "full_name": "Иванов Иван Иванович",
                        "email": "i.i.ivanov@gd-urengoy.gazprom.ru",
                        "ad_login": "i.i.ivanov",
                        "personnel_number": "12345",
                        "department_number": 100,
                    }
                }
            },
        },
        401: {"description": "Токен отсутствует или невалидный"},
    },
)
# @IsAuthenticated
async def get_current_user_info(decoded_token: CurrentUser) -> UserResponse:
    return build_user_response_from_token(decoded_token)
