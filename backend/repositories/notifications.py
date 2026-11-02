from __future__ import annotations
from datetime import datetime
from uuid import UUID
from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, undefer
from models.notification import (
    AgentRegistration,
    NotificationDelivery,
    NotificationExclusion,
    NotificationFile,
    NotificationKind,
    NotificationPayload,
    NotificationSchedule,
)
from repositories.base import (
    add_and_flush,
    execute_scalar_one_or_none,
    execute_scalars_all,
    filter_not_deleted,
    refresh_entity,
)


async def list_kinds(db: AsyncSession, *, active_only: bool = False) -> list[NotificationKind]:
    """Вернуть список видов уведомлений."""
    query: Select[tuple[NotificationKind]] = select(NotificationKind)
    query = filter_not_deleted(query, NotificationKind.deleted_at)
    if active_only:
        query = query.where(NotificationKind.is_active.is_(True))
    query = query.order_by(NotificationKind.code)
    return await execute_scalars_all(db, query)


async def get_kind_by_id(db: AsyncSession, kind_id: UUID) -> NotificationKind | None:
    """Вернуть вид по id."""
    query = select(NotificationKind).where(NotificationKind.id == kind_id)
    query = filter_not_deleted(query, NotificationKind.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def get_kind_by_code(db: AsyncSession, code: str) -> NotificationKind | None:
    """Вернуть вид по коду."""
    query = select(NotificationKind).where(NotificationKind.code == code)
    query = filter_not_deleted(query, NotificationKind.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def create_kind(db: AsyncSession, entity: NotificationKind) -> NotificationKind:
    """Создать вид уведомления."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def list_active_payloads_for_kinds(
    db: AsyncSession,
    kind_ids: list[UUID],
    now: datetime,
) -> list[NotificationPayload]:
    """Вернуть активные payload для набора видов на момент now (файл без байтов)."""
    if not kind_ids:
        return []
    query = (
        select(NotificationPayload)
        .options(selectinload(NotificationPayload.file))
        .where(
            NotificationPayload.kind_id.in_(kind_ids),
            NotificationPayload.is_active.is_(True),
        )
    )
    query = filter_not_deleted(query, NotificationPayload.deleted_at)
    query = query.where(
        or_(NotificationPayload.valid_from.is_(None), NotificationPayload.valid_from <= now),
        or_(NotificationPayload.valid_to.is_(None), NotificationPayload.valid_to >= now),
    )
    query = query.order_by(NotificationPayload.created_at.desc())
    return await execute_scalars_all(db, query)


async def get_payload_by_id(db: AsyncSession, payload_id: UUID) -> NotificationPayload | None:
    """Вернуть payload по id с метаданными файла (без байтов)."""
    query = (
        select(NotificationPayload)
        .options(selectinload(NotificationPayload.file))
        .where(NotificationPayload.id == payload_id)
    )
    query = filter_not_deleted(query, NotificationPayload.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def create_payload(db: AsyncSession, entity: NotificationPayload) -> NotificationPayload:
    """Создать payload."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def create_file(db: AsyncSession, entity: NotificationFile) -> NotificationFile:
    """Создать файл уведомления."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def get_file_by_id(db: AsyncSession, file_id: UUID, *, with_content: bool = False) -> NotificationFile | None:
    """Вернуть файл по id; with_content=True подгружает байты."""
    query = select(NotificationFile).where(NotificationFile.id == file_id)
    query = filter_not_deleted(query, NotificationFile.deleted_at)
    if with_content:
        query = query.options(undefer(NotificationFile.content))
    return await execute_scalar_one_or_none(db, query)


async def list_active_schedules_for_kinds(
    db: AsyncSession,
    kind_ids: list[UUID],
) -> list[NotificationSchedule]:
    """Вернуть активные расписания для набора видов."""
    if not kind_ids:
        return []
    query = select(NotificationSchedule).where(
        NotificationSchedule.kind_id.in_(kind_ids),
        NotificationSchedule.is_active.is_(True),
    )
    query = filter_not_deleted(query, NotificationSchedule.deleted_at)
    return await execute_scalars_all(db, query)


async def create_schedule(db: AsyncSession, entity: NotificationSchedule) -> NotificationSchedule:
    """Создать расписание."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def list_active_exclusions_for_kinds(
    db: AsyncSession,
    kind_ids: list[UUID],
) -> list[NotificationExclusion]:
    """Вернуть активные исключения: глобальные и для указанных видов."""
    query = select(NotificationExclusion).where(NotificationExclusion.is_active.is_(True))
    query = filter_not_deleted(query, NotificationExclusion.deleted_at)
    if not kind_ids:
        query = query.where(NotificationExclusion.kind_id.is_(None))
    else:
        query = query.where(
            or_(
                NotificationExclusion.kind_id.is_(None),
                NotificationExclusion.kind_id.in_(kind_ids),
            )
        )
    return await execute_scalars_all(db, query)


async def create_exclusion(db: AsyncSession, entity: NotificationExclusion) -> NotificationExclusion:
    """Создать исключение."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def create_delivery(db: AsyncSession, entity: NotificationDelivery) -> NotificationDelivery:
    """Создать запись доставки."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def list_exclusions(db: AsyncSession) -> list[NotificationExclusion]:
    """Вернуть все неудалённые исключения."""
    query = select(NotificationExclusion)
    query = filter_not_deleted(query, NotificationExclusion.deleted_at)
    query = query.order_by(NotificationExclusion.created_at.desc())
    return await execute_scalars_all(db, query)


async def list_schedules(db: AsyncSession, kind_id: UUID | None = None) -> list[NotificationSchedule]:
    """Вернуть расписания, опционально по виду."""
    query = select(NotificationSchedule)
    query = filter_not_deleted(query, NotificationSchedule.deleted_at)
    if kind_id is not None:
        query = query.where(NotificationSchedule.kind_id == kind_id)
    return await execute_scalars_all(db, query)


async def list_payloads(db: AsyncSession, kind_id: UUID | None = None) -> list[NotificationPayload]:
    """Вернуть payload'ы с метаданными файла, опционально по виду."""
    query = select(NotificationPayload).options(selectinload(NotificationPayload.file))
    query = filter_not_deleted(query, NotificationPayload.deleted_at)
    if kind_id is not None:
        query = query.where(NotificationPayload.kind_id == kind_id)
    query = query.order_by(NotificationPayload.created_at.desc())
    return await execute_scalars_all(db, query)


async def get_registration_by_user_host(
    db: AsyncSession,
    *,
    username: str,
    hostname: str,
) -> AgentRegistration | None:
    """Вернуть активную регистрацию агента по username+hostname."""
    query = select(AgentRegistration).where(
        AgentRegistration.username == username,
        AgentRegistration.hostname == hostname,
    )
    query = filter_not_deleted(query, AgentRegistration.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def list_active_registrations(db: AsyncSession) -> list[AgentRegistration]:
    """Вернуть все активные регистрации агентов."""
    query = select(AgentRegistration)
    query = filter_not_deleted(query, AgentRegistration.deleted_at)
    query = query.order_by(AgentRegistration.last_seen_at.desc())
    return await execute_scalars_all(db, query)


async def create_registration(db: AsyncSession, entity: AgentRegistration) -> AgentRegistration:
    """Создать регистрацию агента."""
    await add_and_flush(db, entity)
    await refresh_entity(db, entity)
    return entity


async def list_pending_deliveries_for_agent(
    db: AsyncSession,
    *,
    username: str,
    hostname: str,
    since: datetime,
) -> list[NotificationDelivery]:
    """Вернуть не ack доставки агента новее since (с payload и kind)."""
    query = (
        select(NotificationDelivery)
        .options(
            selectinload(NotificationDelivery.kind),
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
    kind_id: UUID,
    username: str,
    hostname: str,
    event_key: str,
) -> NotificationDelivery | None:
    """Вернуть доставку по уникальному ключу события."""
    query = select(NotificationDelivery).where(
        NotificationDelivery.kind_id == kind_id,
        NotificationDelivery.username == username,
        NotificationDelivery.hostname == hostname,
        NotificationDelivery.event_key == event_key,
    )
    query = filter_not_deleted(query, NotificationDelivery.deleted_at)
    return await execute_scalar_one_or_none(db, query)


async def get_open_delivery(
    db: AsyncSession,
    *,
    kind_id: UUID,
    payload_id: UUID,
    username: str,
    hostname: str,
    since: datetime,
) -> NotificationDelivery | None:
    """Вернуть незакрытую доставку с тем же kind+payload у агента (новее since)."""
    query = (
        select(NotificationDelivery)
        .where(
            NotificationDelivery.kind_id == kind_id,
            NotificationDelivery.payload_id == payload_id,
            NotificationDelivery.username == username,
            NotificationDelivery.hostname == hostname,
            NotificationDelivery.acked_at.is_(None),
            NotificationDelivery.created_at >= since,
        )
        .order_by(NotificationDelivery.created_at.desc())
        .limit(1)
    )
    query = filter_not_deleted(query, NotificationDelivery.deleted_at)
    return await execute_scalar_one_or_none(db, query)
