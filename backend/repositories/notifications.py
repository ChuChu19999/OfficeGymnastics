from __future__ import annotations
from datetime import datetime
from uuid import UUID
from sqlalchemy import Select, delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, undefer
from models.notification import (
    AgentRegistration,
    NotificationDelivery,
    NotificationExclusion,
    NotificationFile,
    NotificationPayload,
    NotificationSchedule,
)
from repositories.base import (
    add_and_flush,
    delete_and_flush,
    execute_scalar_one_or_none,
    execute_scalars_all,
    filter_not_deleted,
    refresh_entity,
)


async def get_payload_by_id(db: AsyncSession, payload_id: UUID) -> NotificationPayload | None:
    """Вернуть уведомление по id с метаданными файла (без байтов)."""
    query = (
        select(NotificationPayload)
        .options(selectinload(NotificationPayload.file))
        .where(NotificationPayload.id == payload_id)
    )
    query = filter_not_deleted(query, NotificationPayload.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def create_payload(db: AsyncSession, entity: NotificationPayload) -> NotificationPayload:
    """Создать уведомление."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def delete_payload(db: AsyncSession, entity: NotificationPayload) -> None:
    """Физически удалить уведомление."""
    await delete_and_flush(db, entity)


async def create_file(db: AsyncSession, entity: NotificationFile) -> NotificationFile:
    """Создать файл уведомления."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def delete_file(db: AsyncSession, entity: NotificationFile) -> None:
    """Физически удалить файл уведомления."""
    await delete_and_flush(db, entity)


async def get_file_by_id(db: AsyncSession, file_id: UUID, *, with_content: bool = False) -> NotificationFile | None:
    """Вернуть файл по id; with_content=True подгружает байты."""
    query = select(NotificationFile).where(NotificationFile.id == file_id)
    query = filter_not_deleted(query, NotificationFile.deleted_at)
    if with_content:
        query = query.options(undefer(NotificationFile.content))
    return await execute_scalar_one_or_none(db, query)


async def list_active_schedules_with_payload(
    db: AsyncSession,
) -> list[NotificationSchedule]:
    """Вернуть активные расписания с загруженным уведомлением."""
    query = (
        select(NotificationSchedule)
        .options(
            selectinload(NotificationSchedule.payload).selectinload(NotificationPayload.file),
        )
        .where(NotificationSchedule.is_active.is_(True))
    )
    query = filter_not_deleted(query, NotificationSchedule.deleted_at)
    return await execute_scalars_all(db, query)


async def get_schedule_by_id(db: AsyncSession, schedule_id: UUID) -> NotificationSchedule | None:
    """Вернуть расписание по id."""
    query = select(NotificationSchedule).where(NotificationSchedule.id == schedule_id)
    query = filter_not_deleted(query, NotificationSchedule.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def create_schedule(db: AsyncSession, entity: NotificationSchedule) -> NotificationSchedule:
    """Создать расписание."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def delete_schedule(db: AsyncSession, entity: NotificationSchedule) -> None:
    """Физически удалить расписание."""
    await delete_and_flush(db, entity)


async def list_active_exclusions_for_payload(
    db: AsyncSession,
    payload_id: UUID,
) -> list[NotificationExclusion]:
    """Вернуть исключения: глобальные и для данного уведомления."""
    query = select(NotificationExclusion).where(
        or_(
            NotificationExclusion.payload_id.is_(None),
            NotificationExclusion.payload_id == payload_id,
        )
    )
    query = filter_not_deleted(query, NotificationExclusion.deleted_at)
    return await execute_scalars_all(db, query)


async def get_exclusion_by_id(db: AsyncSession, exclusion_id: UUID) -> NotificationExclusion | None:
    """Вернуть исключение по id."""
    query = select(NotificationExclusion).where(NotificationExclusion.id == exclusion_id)
    query = filter_not_deleted(query, NotificationExclusion.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def create_exclusion(db: AsyncSession, entity: NotificationExclusion) -> NotificationExclusion:
    """Создать исключение."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def delete_exclusion(db: AsyncSession, entity: NotificationExclusion) -> None:
    """Физически удалить исключение."""
    await delete_and_flush(db, entity)


async def create_delivery(db: AsyncSession, entity: NotificationDelivery) -> NotificationDelivery:
    """Создать запись доставки."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def list_exclusions(
    db: AsyncSession,
    *,
    payload_id: UUID | None = None,
) -> list[NotificationExclusion]:
    """Вернуть неудалённые исключения; опционально только для уведомления (+ глобальные не фильтруем)."""
    query = select(NotificationExclusion)
    query = filter_not_deleted(query, NotificationExclusion.deleted_at)
    if payload_id is not None:
        query = query.where(NotificationExclusion.payload_id == payload_id)
    query = query.order_by(NotificationExclusion.created_at.desc())
    return await execute_scalars_all(db, query)


async def list_schedules(
    db: AsyncSession,
    *,
    payload_id: UUID | None = None,
) -> list[NotificationSchedule]:
    """Вернуть расписания; опционально по уведомлению."""
    query = select(NotificationSchedule).options(selectinload(NotificationSchedule.payload))
    query = filter_not_deleted(query, NotificationSchedule.deleted_at)
    if payload_id is not None:
        query = query.where(NotificationSchedule.payload_id == payload_id)
    return await execute_scalars_all(db, query)


async def list_payloads(db: AsyncSession) -> list[NotificationPayload]:
    """Вернуть уведомления с метаданными файла."""
    query = select(NotificationPayload).options(selectinload(NotificationPayload.file))
    query = filter_not_deleted(query, NotificationPayload.deleted_at)
    query = query.order_by(NotificationPayload.created_at.desc())
    return await execute_scalars_all(db, query)


async def get_registration_by_user_host(
    db: AsyncSession,
    *,
    username: str,
    hostname: str,
    include_deleted: bool = False,
) -> AgentRegistration | None:
    """Вернуть регистрацию агента по username+hostname (по умолчанию только активную)."""
    query = select(AgentRegistration).where(
        AgentRegistration.username == username,
        AgentRegistration.hostname == hostname,
    )
    if not include_deleted:
        query = filter_not_deleted(query, AgentRegistration.deleted_at)
    else:
        query = query.order_by(
            AgentRegistration.deleted_at.asc().nullsfirst(),
            AgentRegistration.last_seen_at.desc(),
        )
    return await execute_scalar_one_or_none(db, query)


async def list_active_registrations(db: AsyncSession) -> list[AgentRegistration]:
    """Вернуть регистрации, которым можно слать уведомления (не удалены и не заблокированы)."""
    query = select(AgentRegistration).where(AgentRegistration.is_disabled.is_(False))
    query = filter_not_deleted(query, AgentRegistration.deleted_at)
    query = query.order_by(AgentRegistration.last_seen_at.desc())
    return await execute_scalars_all(db, query)


async def create_registration(db: AsyncSession, entity: AgentRegistration) -> AgentRegistration:
    """Создать регистрацию агента."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def get_registration_by_id(
    db: AsyncSession,
    registration_id: UUID,
    *,
    include_deleted: bool = False,
) -> AgentRegistration | None:
    """Вернуть регистрацию по id."""
    query = select(AgentRegistration).where(AgentRegistration.id == registration_id)
    if not include_deleted:
        query = filter_not_deleted(query, AgentRegistration.deleted_at)
    return await execute_scalar_one_or_none(db, query)


def _apply_registration_db_filters(
    query: Select[tuple[AgentRegistration]],
    *,
    username: str | None,
    hostname: str | None,
    callback_base_url: str | None,
    is_active: bool | None,
) -> Select[tuple[AgentRegistration]]:
    if username:
        query = query.where(AgentRegistration.username.ilike(f"%{username.strip()}%"))
    if hostname:
        query = query.where(AgentRegistration.hostname.ilike(f"%{hostname.strip()}%"))
    if callback_base_url:
        query = query.where(AgentRegistration.callback_base_url.ilike(f"%{callback_base_url.strip()}%"))
    if is_active is True:
        query = query.where(AgentRegistration.is_disabled.is_(False))
    elif is_active is False:
        query = query.where(AgentRegistration.is_disabled.is_(True))
    return query


async def list_registrations(
    db: AsyncSession,
    *,
    username: str | None = None,
    hostname: str | None = None,
    callback_base_url: str | None = None,
    is_active: bool | None = None,
) -> list[AgentRegistration]:
    """Вернуть регистрации с фильтрами по полям БД (включая soft-deleted при is_active=None/False)."""
    query = select(AgentRegistration)
    query = _apply_registration_db_filters(
        query,
        username=username,
        hostname=hostname,
        callback_base_url=callback_base_url,
        is_active=is_active,
    )
    query = query.order_by(AgentRegistration.last_seen_at.desc())
    return await execute_scalars_all(db, query)


async def list_pending_deliveries_for_agent(
    db: AsyncSession,
    *,
    username: str,
    hostname: str,
    since: datetime,
) -> list[NotificationDelivery]:
    """Вернуть не ack доставки агента новее since (с уведомлением)."""
    query = (
        select(NotificationDelivery)
        .options(
            selectinload(NotificationDelivery.payload).selectinload(NotificationPayload.file),
        )
        .where(
            NotificationDelivery.username == username,
            NotificationDelivery.hostname == hostname,
            NotificationDelivery.acked_at.is_(None),
            NotificationDelivery.created_at >= since,
        )
    )
    query = filter_not_deleted(query, NotificationDelivery.deleted_at)
    query = query.order_by(NotificationDelivery.created_at.asc())
    return await execute_scalars_all(db, query)


async def get_deliveries_by_ids(
    db: AsyncSession,
    delivery_ids: list[UUID],
) -> list[NotificationDelivery]:
    """Вернуть доставки по списку id."""
    if not delivery_ids:
        return []
    query = select(NotificationDelivery).where(NotificationDelivery.id.in_(delivery_ids))
    query = filter_not_deleted(query, NotificationDelivery.deleted_at)
    return await execute_scalars_all(db, query)


async def get_delivery_by_event(
    db: AsyncSession,
    *,
    payload_id: UUID,
    username: str,
    hostname: str,
    event_key: str,
) -> NotificationDelivery | None:
    """Вернуть доставку по уникальному ключу события."""
    query = select(NotificationDelivery).where(
        NotificationDelivery.payload_id == payload_id,
        NotificationDelivery.username == username,
        NotificationDelivery.hostname == hostname,
        NotificationDelivery.event_key == event_key,
    )
    query = filter_not_deleted(query, NotificationDelivery.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def list_open_deliveries_for_payload(
    db: AsyncSession,
    *,
    payload_id: UUID,
    since: datetime,
) -> list[NotificationDelivery]:
    """Вернуть незакрытые доставки данного уведомления новее since."""
    query = (
        select(NotificationDelivery)
        .where(
            NotificationDelivery.payload_id == payload_id,
            NotificationDelivery.acked_at.is_(None),
            NotificationDelivery.created_at >= since,
        )
        .order_by(NotificationDelivery.created_at.desc())
    )
    query = filter_not_deleted(query, NotificationDelivery.deleted_at)
    return await execute_scalars_all(db, query)


async def delete_deliveries_older_than(db: AsyncSession, *, cutoff: datetime) -> int:
    """Физически удалить доставки старше cutoff. Вернуть число удалённых строк."""
    result = await db.execute(delete(NotificationDelivery).where(NotificationDelivery.created_at < cutoff))
    return int(getattr(result, "rowcount", 0) or 0)


async def ack_deliveries_created_before(
    db: AsyncSession,
    *,
    cutoff: datetime,
    acked_at: datetime,
) -> int:
    """Пометить незакрытые доставки старше cutoff как закрытые. Вернуть число строк."""
    result = await db.execute(
        update(NotificationDelivery)
        .where(
            NotificationDelivery.acked_at.is_(None),
            NotificationDelivery.deleted_at.is_(None),
            NotificationDelivery.created_at < cutoff,
        )
        .values(acked_at=acked_at)
    )
    return int(getattr(result, "rowcount", 0) or 0)
