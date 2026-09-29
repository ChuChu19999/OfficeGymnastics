from __future__ import annotations
from collections import defaultdict
from datetime import datetime, time
import hashlib
from uuid import UUID
import pendulum
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from core.config import settings
from core.exceptions import ConflictError, DomainValidationError, NotFoundError
from models.notification import (
    NotificationDelivery,
    NotificationExclusion,
    NotificationFile,
    NotificationKind,
    NotificationPayload,
    NotificationSchedule,
    ScheduleMode,
)
from repositories import notifications as repo
from repositories.base import flush_entity, refresh_entity
from schemas.notifications import (
    AgentDeliveryItem,
    AgentTickRequest,
    AgentTickResponse,
    ExclusionCreate,
    KindCreate,
    KindUpdate,
    PayloadCreate,
    PayloadResponse,
    ScheduleCreate,
)


def now_local() -> datetime:
    """Вернуть текущее корпоративное локальное время без timezone."""
    return pendulum.now(settings.APP_TIMEZONE).naive()


def _parse_hhmm(value: str) -> time:
    """Разобрать HH:MM в time."""
    try:
        return datetime.strptime(value.strip(), "%H:%M").time()
    except ValueError as exc:
        raise DomainValidationError(f"Некорректное время {value!r}, ожидается HH:MM") from exc


def _minutes_of(t: time) -> int:
    return t.hour * 60 + t.minute


def schedule_matches(schedule: NotificationSchedule, now: datetime) -> bool:
    """Проверить, попадает ли now в слот расписания."""
    if schedule.workdays_only and now.weekday() >= 5:
        return False
    cur = _minutes_of(now.time().replace(second=0, microsecond=0))
    if schedule.work_start is not None and schedule.work_end is not None:
        start = _minutes_of(schedule.work_start)
        end = _minutes_of(schedule.work_end)
        if cur < start or cur >= end:
            return False
    mode = schedule.mode
    if mode == ScheduleMode.FIXED_TIMES.value:
        times = {_parse_hhmm(str(item)) for item in (schedule.fixed_times or [])}
        return now.time().replace(second=0, microsecond=0) in {t.replace(second=0, microsecond=0) for t in times}
    if mode == ScheduleMode.INTERVAL.value:
        if not schedule.interval_minutes or schedule.interval_minutes < 1:
            return False
        start_min = _minutes_of(schedule.work_start) if schedule.work_start else 0
        if (cur - start_min) % schedule.interval_minutes != 0:
            return False
        return cur >= start_min
    return False


def exclusion_matches(
    exclusion: NotificationExclusion,
    *,
    username: str,
    hostname: str,
    day: datetime,
) -> bool:
    """Проверить, применяется ли исключение к агенту."""
    if exclusion.username and exclusion.username.lower() != username.lower():
        return False
    if exclusion.hostname and exclusion.hostname.lower() != hostname.lower():
        return False
    d = day.date()
    if exclusion.date_from and d < exclusion.date_from:
        return False
    return not (exclusion.date_to is not None and d > exclusion.date_to)


def payload_to_response(payload: NotificationPayload) -> PayloadResponse:
    """Собрать ответ payload без бинарных данных файла."""
    file_meta = payload.file
    return PayloadResponse(
        id=payload.id,
        kind_id=payload.kind_id,
        file_id=payload.file_id,
        title=payload.title,
        body=payload.body,
        file_content_type=file_meta.content_type if file_meta else None,
        file_checksum=file_meta.checksum if file_meta else None,
        has_file=payload.file_id is not None,
        is_active=payload.is_active,
        valid_from=payload.valid_from,
        valid_to=payload.valid_to,
        created_at=payload.created_at,
        updated_at=payload.updated_at,
    )


async def require_kind_by_id(db: AsyncSession, kind_id: UUID) -> NotificationKind:
    """Вернуть вид по id или NotFoundError."""
    entity = await repo.get_kind_by_id(db, kind_id)
    if entity is None:
        raise NotFoundError("Вид уведомления не найден")
    return entity


async def require_payload_by_id(db: AsyncSession, payload_id: UUID) -> NotificationPayload:
    """Вернуть payload по id или NotFoundError."""
    entity = await repo.get_payload_by_id(db, payload_id)
    if entity is None:
        raise NotFoundError("Payload не найден")
    return entity


async def require_file_by_id(
    db: AsyncSession,
    file_id: UUID,
    *,
    with_content: bool = False,
) -> NotificationFile:
    """Вернуть файл по id или NotFoundError."""
    entity = await repo.get_file_by_id(db, file_id, with_content=with_content)
    if entity is None:
        raise NotFoundError("Файл не найден")
    return entity


async def create_kind(db: AsyncSession, data: KindCreate) -> NotificationKind:
    """Создать вид уведомления."""
    existing = await repo.get_kind_by_code(db, data.code.strip())
    if existing is not None:
        raise ConflictError(f"Вид с кодом {data.code!r} уже существует")
    entity = NotificationKind(
        code=data.code.strip(),
        name=data.name.strip(),
        description=data.description,
        is_active=data.is_active,
    )
    return await repo.create_kind(db, entity)


async def update_kind(db: AsyncSession, kind_id: UUID, data: KindUpdate) -> NotificationKind:
    """Обновить вид уведомления."""
    entity = await require_kind_by_id(db, kind_id)
    if data.name is not None:
        entity.name = data.name.strip()
    if data.description is not None:
        entity.description = data.description
    if data.is_active is not None:
        entity.is_active = data.is_active
    await flush_entity(db)
    await refresh_entity(db, entity)
    return entity


async def create_payload(db: AsyncSession, data: PayloadCreate) -> PayloadResponse:
    """Создать текстовый payload (картинка — отдельным эндпоинтом)."""
    await require_kind_by_id(db, data.kind_id)
    entity = NotificationPayload(
        kind_id=data.kind_id,
        title=data.title.strip(),
        body=data.body.strip(),
        is_active=data.is_active,
        valid_from=data.valid_from,
        valid_to=data.valid_to,
    )
    created = await repo.create_payload(db, entity)
    return payload_to_response(created)


async def set_payload_image(
    db: AsyncSession,
    payload_id: UUID,
    *,
    content: bytes,
    content_type: str,
    original_name: str | None = None,
) -> PayloadResponse:
    """Сохранить файл в notification_files и привязать к payload."""
    payload = await require_payload_by_id(db, payload_id)
    if not content:
        raise DomainValidationError("Пустой файл")
    old_file_id = payload.file_id
    file_entity = NotificationFile(
        content=content,
        content_type=content_type or "application/octet-stream",
        checksum=hashlib.sha256(content).hexdigest(),
        original_name=original_name,
    )
    file_entity = await repo.create_file(db, file_entity)
    payload.file_id = file_entity.id
    await flush_entity(db)
    if old_file_id is not None:
        old_file = await repo.get_file_by_id(db, old_file_id)
        if old_file is not None:
            old_file.soft_delete()
            await flush_entity(db)
    refreshed = await require_payload_by_id(db, payload_id)
    return payload_to_response(refreshed)


async def create_schedule(db: AsyncSession, data: ScheduleCreate) -> NotificationSchedule:
    """Создать расписание вида."""
    await require_kind_by_id(db, data.kind_id)
    if data.mode == ScheduleMode.FIXED_TIMES.value:
        if not data.fixed_times:
            raise DomainValidationError("Для fixed_times нужен непустой список времён")
        for item in data.fixed_times:
            _parse_hhmm(item)
    if data.mode == ScheduleMode.INTERVAL.value and not data.interval_minutes:
        raise DomainValidationError("Для interval нужен interval_minutes")
    entity = NotificationSchedule(
        kind_id=data.kind_id,
        mode=data.mode,
        fixed_times=list(data.fixed_times),
        interval_minutes=data.interval_minutes,
        workdays_only=data.workdays_only,
        work_start=data.work_start,
        work_end=data.work_end,
        is_active=data.is_active,
    )
    return await repo.create_schedule(db, entity)


async def create_exclusion(db: AsyncSession, data: ExclusionCreate) -> NotificationExclusion:
    """Создать исключение."""
    if data.kind_id is not None:
        await require_kind_by_id(db, data.kind_id)
    if data.date_from and data.date_to and data.date_to < data.date_from:
        raise DomainValidationError("date_to раньше date_from")
    entity = NotificationExclusion(
        kind_id=data.kind_id,
        username=data.username.strip() if data.username else None,
        hostname=data.hostname.strip() if data.hostname else None,
        date_from=data.date_from,
        date_to=data.date_to,
        reason=data.reason,
        is_active=data.is_active,
    )
    return await repo.create_exclusion(db, entity)


async def _try_create_delivery(db: AsyncSession, entity: NotificationDelivery) -> NotificationDelivery | None:
    """Создать доставку; при гонке по unique-слоту вернуть None."""
    try:
        async with db.begin_nested():
            return await repo.create_delivery(db, entity)
    except IntegrityError:
        return None


async def agent_tick(db: AsyncSession, request: AgentTickRequest) -> AgentTickResponse:
    """Определить, какие уведомления нужно показать агенту прямо сейчас."""
    now = now_local()
    slot_at = now.replace(second=0, microsecond=0)
    kinds = await repo.list_kinds(db, active_only=True)
    if request.kinds:
        wanted = {code.strip() for code in request.kinds if code.strip()}
        kinds = [k for k in kinds if k.code in wanted]
    if not kinds:
        return AgentTickResponse(items=[], server_time=now)

    kind_ids = [kind.id for kind in kinds]
    exclusions = await repo.list_active_exclusions_for_kinds(db, kind_ids)
    schedules = await repo.list_active_schedules_for_kinds(db, kind_ids)
    payloads = await repo.list_active_payloads_for_kinds(db, kind_ids, now)
    deliveries = await repo.list_deliveries_for_slot(
        db,
        kind_ids=kind_ids,
        username=request.username,
        hostname=request.hostname,
        slot_at=slot_at,
    )

    exclusions_by_kind: dict[UUID | None, list[NotificationExclusion]] = defaultdict(list)
    for exclusion in exclusions:
        exclusions_by_kind[exclusion.kind_id].append(exclusion)

    schedules_by_kind: dict[UUID, list[NotificationSchedule]] = defaultdict(list)
    for schedule in schedules:
        schedules_by_kind[schedule.kind_id].append(schedule)

    payloads_by_kind: dict[UUID, list[NotificationPayload]] = defaultdict(list)
    for payload in payloads:
        payloads_by_kind[payload.kind_id].append(payload)

    delivered_kind_ids = {delivery.kind_id for delivery in deliveries}

    items: list[AgentDeliveryItem] = []
    for kind in kinds:
        kind_exclusions = exclusions_by_kind[None] + exclusions_by_kind[kind.id]
        if any(
            exclusion_matches(ex, username=request.username, hostname=request.hostname, day=now)
            for ex in kind_exclusions
        ):
            continue
        if not any(schedule_matches(sch, now) for sch in schedules_by_kind[kind.id]):
            continue
        kind_payloads = payloads_by_kind[kind.id]
        if not kind_payloads:
            continue
        if kind.id in delivered_kind_ids:
            continue
        payload = kind_payloads[0]
        delivery = NotificationDelivery(
            kind_id=kind.id,
            payload_id=payload.id,
            username=request.username,
            hostname=request.hostname,
            slot_at=slot_at,
            delivered_at=now,
        )
        created = await _try_create_delivery(db, delivery)
        if created is None:
            continue
        image_url = None
        image_checksum = None
        if payload.file_id is not None:
            image_url = f"/api/v1/agent/files/{payload.file_id}"
            if payload.file is not None:
                image_checksum = payload.file.checksum
        items.append(
            AgentDeliveryItem(
                kind_code=kind.code,
                kind_name=kind.name,
                delivery_id=created.id,
                payload_id=payload.id,
                title=payload.title,
                body=payload.body,
                image_url=image_url,
                image_checksum=image_checksum,
                slot_at=slot_at,
            )
        )
    return AgentTickResponse(items=items, server_time=now)


async def list_kinds(db: AsyncSession, *, active_only: bool = False) -> list[NotificationKind]:
    """Вернуть список видов."""
    return await repo.list_kinds(db, active_only=active_only)


async def list_payloads(db: AsyncSession, kind_id: UUID | None = None) -> list[PayloadResponse]:
    """Вернуть список payload с метаданными файла."""
    items = await repo.list_payloads(db, kind_id=kind_id)
    return [payload_to_response(item) for item in items]


async def list_schedules(db: AsyncSession, kind_id: UUID | None = None) -> list[NotificationSchedule]:
    """Вернуть список расписаний."""
    return await repo.list_schedules(db, kind_id=kind_id)


async def list_exclusions(db: AsyncSession) -> list[NotificationExclusion]:
    """Вернуть список исключений."""
    return await repo.list_exclusions(db)


async def get_file_content(db: AsyncSession, file_id: UUID) -> tuple[bytes, str]:
    """Вернуть байты файла и content-type."""
    file_entity = await require_file_by_id(db, file_id, with_content=True)
    return file_entity.content, file_entity.content_type
