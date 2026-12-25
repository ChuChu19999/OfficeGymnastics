from __future__ import annotations
import re
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from core.exceptions import NotFoundError
from models.notification import AgentRegistration
from repositories import notifications as repo
from repositories.base import flush_entity, refresh_entity
from schemas.notifications import (
    RegistrationListResponse,
    RegistrationResponse,
    RegistrationUpdate,
)
from services.hr_employees import (
    EmployeeDirectoryInfo,
    get_employees_directory_by_logins,
    normalize_ad_login,
)

_NATURAL_SPLIT = re.compile(r"(\d+)")

_DEFAULT_SORT_BY = "last_seen_at"

_SORTABLE_FIELDS = frozenset(
    {
        "employee_full_name",
        "username",
        "employee_department",
        "employee_division",
        "hostname",
        "callback_base_url",
        "last_seen_at",
        "created_at",
        "is_active",
    }
)


async def require_registration_by_id(
    db: AsyncSession,
    registration_id: UUID,
    *,
    include_deleted: bool = True,
) -> AgentRegistration:
    """Вернуть регистрацию по id или NotFoundError."""
    entity = await repo.get_registration_by_id(
        db,
        registration_id,
        include_deleted=include_deleted,
    )
    if entity is None:
        raise NotFoundError("Регистрация не найдена")
    return entity


def _directory_for(
    entity: AgentRegistration,
    directory: dict[str, EmployeeDirectoryInfo],
) -> EmployeeDirectoryInfo:
    key = normalize_ad_login(entity.username)
    info = directory.get(key)
    if info is not None:
        return info
    return EmployeeDirectoryInfo(
        full_name="Неизвестный пользователь",
        department=None,
        division=None,
        status="unknown",
    )


def _to_response(
    entity: AgentRegistration,
    info: EmployeeDirectoryInfo,
) -> RegistrationResponse:
    return RegistrationResponse(
        id=entity.id,
        username=entity.username,
        hostname=entity.hostname,
        callback_base_url=entity.callback_base_url,
        last_seen_at=entity.last_seen_at,
        created_at=entity.created_at,
        is_active=not entity.is_disabled,
        employee_full_name=info.full_name,
        employee_department=info.department,
        employee_division=info.division,
    )


def _matches_text(haystack: str | None, needle: str | None) -> bool:
    if not needle or not needle.strip():
        return True
    if haystack is None:
        return False
    return needle.strip().lower() in haystack.lower()


def _natural_key(value: str) -> tuple[tuple[int, int | str], ...]:
    """Ключ сортировки с числами как int: 2 < 10, а не лексикографически «10» < «2»."""
    parts: list[tuple[int, int | str]] = []
    for part in _NATURAL_SPLIT.split(value):
        if not part:
            continue
        if part.isdigit():
            parts.append((0, int(part)))
        else:
            parts.append((1, part.casefold()))
    return tuple(parts)


def _sort_key(item: RegistrationResponse, sort_by: str):
    value = getattr(item, sort_by, None)
    if isinstance(value, bool):
        return (0, (0 if value else 1,))
    if value is None:
        return (1, ())
    if isinstance(value, str):
        return (0, _natural_key(value))
    # datetime / date — по ISO, чтобы asc/desc стабильно менял порядок.
    isoformat = getattr(value, "isoformat", None)
    if callable(isoformat):
        return (0, (isoformat(),))
    return (0, _natural_key(str(value)))


async def _collect_registration_items(
    db: AsyncSession,
    *,
    username: str | None = None,
    hostname: str | None = None,
    callback_base_url: str | None = None,
    is_active: bool | None = None,
    employee_full_name: str | None = None,
    employee_department: str | None = None,
    employee_division: str | None = None,
    sort_by: str = _DEFAULT_SORT_BY,
    sort_order: str = "desc",
) -> list[RegistrationResponse]:
    """Собрать регистрации с HR-обогащением, фильтрами и сортировкой (без пагинации)."""
    rows = await repo.list_registrations(
        db,
        username=username,
        hostname=hostname,
        callback_base_url=callback_base_url,
        is_active=is_active,
    )
    directory = await get_employees_directory_by_logins([row.username for row in rows])
    items = [_to_response(row, _directory_for(row, directory)) for row in rows]

    if employee_full_name or employee_department or employee_division:
        items = [
            item
            for item in items
            if _matches_text(item.employee_full_name, employee_full_name)
            and _matches_text(item.employee_department, employee_department)
            and _matches_text(item.employee_division, employee_division)
        ]

    field = sort_by if sort_by in _SORTABLE_FIELDS else _DEFAULT_SORT_BY
    reverse = sort_order.lower() != "asc"
    items.sort(key=lambda item: _sort_key(item, field), reverse=reverse)
    return items


async def list_registrations(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 20,
    username: str | None = None,
    hostname: str | None = None,
    callback_base_url: str | None = None,
    is_active: bool | None = None,
    employee_full_name: str | None = None,
    employee_department: str | None = None,
    employee_division: str | None = None,
    sort_by: str = _DEFAULT_SORT_BY,
    sort_order: str = "desc",
) -> RegistrationListResponse:
    """Список регистраций с HR-обогащением, фильтрами и серверной пагинацией."""
    safe_page = max(page, 1)
    safe_size = min(max(page_size, 1), 100)
    items = await _collect_registration_items(
        db,
        username=username,
        hostname=hostname,
        callback_base_url=callback_base_url,
        is_active=is_active,
        employee_full_name=employee_full_name,
        employee_department=employee_department,
        employee_division=employee_division,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    total = len(items)
    start = (safe_page - 1) * safe_size
    page_items = items[start : start + safe_size]
    return RegistrationListResponse(
        items=page_items,
        total=total,
        page=safe_page,
        page_size=safe_size,
    )


async def search_registrations(
    db: AsyncSession,
    *,
    search_fio: str,
) -> list[RegistrationResponse]:
    """Все регистрации по части ФИО (для пикера исключений, без пагинации)."""
    return await _collect_registration_items(
        db,
        employee_full_name=search_fio.strip(),
        sort_by="employee_full_name",
        sort_order="asc",
    )


async def update_registration(
    db: AsyncSession,
    registration_id: UUID,
    data: RegistrationUpdate,
) -> RegistrationResponse:
    """Изменить ручную блокировку регистрации (is_disabled); register агента её не снимает."""
    entity = await require_registration_by_id(db, registration_id, include_deleted=True)
    entity.is_disabled = not data.is_active
    await flush_entity(db)
    await refresh_entity(db, entity)
    directory = await get_employees_directory_by_logins([entity.username])
    return _to_response(entity, _directory_for(entity, directory))
