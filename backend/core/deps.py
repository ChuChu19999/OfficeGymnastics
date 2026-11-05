from typing import Annotated
from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from core.config import settings
from core.database import get_db
from core.exceptions import ForbiddenError
from core.security import get_current_user

# scope="function": commit до отправки ответа (иначе invalidate на фронте читает ещё не закоммиченные данные).
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
CurrentUser = Annotated[dict, Depends(get_current_user)]


def require_agent_token(x_agent_token: Annotated[str | None, Header(alias="X-Agent-Token")] = None) -> None:
    """Проверить общий секрет агента, если он задан в настройках."""
    expected = settings.AGENT_SHARED_TOKEN.strip()
    if not expected:
        return
    if not x_agent_token or x_agent_token != expected:
        raise ForbiddenError("Неверный или отсутствующий X-Agent-Token")
