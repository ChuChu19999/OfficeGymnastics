from __future__ import annotations
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from core.exceptions import ConflictError, NotFoundError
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

_DEFAULT_SORT_BY = "last_seen_at"

_SORTABLE_FIELDS = frozenset(
    {
        "employee_full_name",
        "username",
        "employee_department",
        "employee_division",
        "hostname",
        "callback_base_url",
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
        is_active=entity.deleted_at is None,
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


def _sort_key(item: RegistrationResponse, sort_by: str):
    value = getattr(item, sort_by, None)
    if isinstance(value, bool):
        return (0 if value else 1, "")
    if value is None:
        return (1, "")
    if isinstance(value, str):
        return (0, value.casefold())
    # datetime / date — по ISO, чтобы asc/desc стабильно менял порядок.
    isoformat = getattr(value, "isoformat", None)
    if callable(isoformat):
        return (0, isoformat())
    return (0, str(value))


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

    total = len(items)
    start = (safe_page - 1) * safe_size
    page_items = items[start : start + safe_size]
    return RegistrationListResponse(
        items=page_items,
        total=total,
        page=safe_page,
        page_size=safe_size,
    )


async def update_registration(
    db: AsyncSession,
    registration_id: UUID,
    data: RegistrationUpdate,
) -> RegistrationResponse:
    """Изменить только активность регистрации (soft-delete / восстановление)."""
    entity = await require_registration_by_id(db, registration_id, include_deleted=True)

    if data.is_active:
        conflict = await repo.get_registration_by_user_host(
            db,
            username=entity.username,
            hostname=entity.hostname,
            include_deleted=False,
        )
        if conflict is not None and conflict.id != entity.id:
            raise ConflictError("Уже есть активная регистрация с тем же username и hostname")
        entity.deleted_at = None
    elif entity.deleted_at is None:
        entity.soft_delete()

    await flush_entity(db)
    await refresh_entity(db, entity)
    directory = await get_employees_directory_by_logins([entity.username])
    return _to_response(entity, _directory_for(entity, directory))
