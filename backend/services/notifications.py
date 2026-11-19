from __future__ import annotations
from datetime import datetime, time, timedelta
import hashlib
from urllib.parse import quote
from uuid import UUID, uuid4
import pendulum
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from core.agent_webhook_client import post_agent_notify_many
from core.config import settings
from core.exceptions import ConflictError, DomainValidationError, NotFoundError
from core.logger import logger
from models.notification import (
    AgentRegistration,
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
    AgentAckRequest,
    AgentAckResponse,
    AgentDeliveryItem,
    AgentRegisterRequest,
    AgentRegisterResponse,
    AgentUnregisterRequest,
    BroadcastCreate,
    BroadcastResponse,
    ExclusionCreate,
    ExclusionUpdate,
    KindCreate,
    KindUpdate,
    PayloadCreate,
    PayloadResponse,
    PayloadUpdate,
    ScheduleCreate,
    ScheduleUpdate,
)
from services.fanout_guard import run_fanout_exclusive
from utils.notification_preview_html import build_payload_preview_html
from utils.payload_file_types import normalize_payload_attachment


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


def _interval_slot_minutes(
    interval_minutes: int,
    work_start: time | None,
    work_end: time | None,
) -> set[int]:
    """Собрать минуты суток для interval — как список времён у fixed_times.

    Оба края окна заданы → слоты в [work_start, work_end).
    Иначе → слоты с 00:00 до 24:00 (последний на сетке, для 5 мин это 23:55).
    """
    if work_start is not None and work_end is not None:
        start = _minutes_of(work_start)
        end = _minutes_of(work_end)
    else:
        start = 0
        end = 24 * 60
    if interval_minutes < 1 or end <= start:
        return set()
    return set(range(start, end, interval_minutes))


def _fixed_slot_minutes(schedule: NotificationSchedule) -> set[int]:
    """Собрать минуты суток для fixed_times (с учётом окна работы, если задано)."""
    times = {_parse_hhmm(str(item)) for item in (schedule.fixed_times or [])}
    slots = {_minutes_of(item.replace(second=0, microsecond=0)) for item in times}
    if schedule.work_start is not None and schedule.work_end is not None:
        start = _minutes_of(schedule.work_start)
        end = _minutes_of(schedule.work_end)
        slots = {minute for minute in slots if start <= minute < end}
    return slots


def _schedule_slot_minutes(schedule: NotificationSchedule) -> set[int]:
    """Вернуть набор минут-слотов расписания на сутки."""
    if schedule.mode == ScheduleMode.FIXED_TIMES.value:
        return _fixed_slot_minutes(schedule)
    if schedule.mode == ScheduleMode.INTERVAL.value:
        if not schedule.interval_minutes or schedule.interval_minutes < 1:
            return set()
        return _interval_slot_minutes(
            schedule.interval_minutes,
            schedule.work_start,
            schedule.work_end,
        )
    return set()


def schedule_matches(schedule: NotificationSchedule, now: datetime) -> bool:
    """Проверить, попадает ли now в слот расписания."""
    if schedule.workdays_only and now.weekday() >= 5:
        return False
    cur = _minutes_of(now.time().replace(second=0, microsecond=0))
    return cur in _schedule_slot_minutes(schedule)


def exclusion_matches(
    exclusion: NotificationExclusion,
    *,
    username: str,
    hostname: str,
) -> bool:
    """Проверить, применяется ли исключение к агенту."""
    if exclusion.username and exclusion.username.lower() != username.lower():
        return False
    return not (exclusion.hostname and exclusion.hostname.lower() != hostname.lower())


def payload_to_response(payload: NotificationPayload) -> PayloadResponse:
    """Собрать ответ уведомления без бинарных данных файла."""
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
        preview_url=f"/api/v1/payloads/{payload.id}/preview",
        created_at=payload.created_at,
        updated_at=payload.updated_at,
    )


def _slot_event_key(slot_at: datetime) -> str:
    return f"slot:{slot_at.strftime('%Y-%m-%dT%H:%M:%S')}"


def _agent_interested(registration: AgentRegistration, kind_code: str) -> bool:
    kinds = [str(code).strip() for code in (registration.kinds or []) if str(code).strip()]
    if not kinds:
        return True
    return kind_code in kinds


def _delivery_item(
    *,
    kind: NotificationKind,
    payload: NotificationPayload,
    delivery: NotificationDelivery,
) -> AgentDeliveryItem:
    image_url = None
    image_checksum = None
    if payload.file_id is not None:
        image_url = f"/api/v1/agent/files/{payload.file_id}"
        if payload.file is not None:
            image_checksum = payload.file.checksum
    return AgentDeliveryItem(
        kind_code=kind.code,
        kind_name=kind.name,
        delivery_id=delivery.id,
        payload_id=payload.id,
        title=payload.title,
        body=payload.body,
        image_url=image_url,
        image_checksum=image_checksum,
        slot_at=delivery.slot_at,
        priority=delivery.priority or "normal",
    )


def _webhook_payload(item: AgentDeliveryItem) -> dict:
    return {
        "delivery_id": str(item.delivery_id),
        "kind_code": item.kind_code,
        "kind_name": item.kind_name,
        "payload_id": str(item.payload_id),
        "title": item.title,
        "body": item.body,
        "image_url": item.image_url,
        "image_checksum": item.image_checksum,
        "slot_at": item.slot_at.isoformat(sep="T", timespec="seconds"),
        "priority": item.priority,
    }


async def require_kind_by_id(db: AsyncSession, kind_id: UUID) -> NotificationKind:
    """Вернуть вид по id или NotFoundError."""
    entity = await repo.get_kind_by_id(db, kind_id)
    if entity is None:
        raise NotFoundError("Вид уведомления не найден")
    return entity


async def require_kind_by_code(db: AsyncSession, code: str) -> NotificationKind:
    """Вернуть вид по коду или NotFoundError."""
    entity = await repo.get_kind_by_code(db, code.strip())
    if entity is None:
        raise NotFoundError(f"Вид уведомления с кодом {code!r} не найден")
    return entity


async def require_payload_by_id(db: AsyncSession, payload_id: UUID) -> NotificationPayload:
    """Вернуть уведомление по id или NotFoundError."""
    entity = await repo.get_payload_by_id(db, payload_id)
    if entity is None:
        raise NotFoundError("Уведомление не найдено")
    return entity


async def require_schedule_by_id(db: AsyncSession, schedule_id: UUID) -> NotificationSchedule:
    """Вернуть расписание по id или NotFoundError."""
    entity = await repo.get_schedule_by_id(db, schedule_id)
    if entity is None:
        raise NotFoundError("Расписание не найдено")
    return entity


async def require_exclusion_by_id(db: AsyncSession, exclusion_id: UUID) -> NotificationExclusion:
    """Вернуть исключение по id или NotFoundError."""
    entity = await repo.get_exclusion_by_id(db, exclusion_id)
    if entity is None:
        raise NotFoundError("Исключение не найдено")
    return entity


async def build_payload_preview_page(
    db: AsyncSession,
    payload_id: UUID,
    *,
    access_token: str | None = None,
) -> str:
    """Собрать HTML-страницу предпросмотра уведомления."""
    payload = await require_payload_by_id(db, payload_id)
    file_url = None
    file_content_type = None
    if payload.file_id is not None:
        # Относительно /preview: абсолютный /api/... на проде теряет /officegym → 404.
        file_url = "image"
        if access_token:
            file_url = f"image?access_token={quote(access_token, safe='')}"
        if payload.file is not None:
            file_content_type = payload.file.content_type
    return build_payload_preview_html(
        title=payload.title,
        body=payload.body,
        file_url=file_url,
        file_content_type=file_content_type,
    )


async def get_payload_image_content(db: AsyncSession, payload_id: UUID) -> tuple[bytes, str]:
    """Вернуть байты вложения уведомления (изображение или HTML) или NotFoundError."""
    payload = await require_payload_by_id(db, payload_id)
    if payload.file_id is None:
        raise NotFoundError("У этого уведомления нет вложения")
    return await get_file_content(db, payload.file_id)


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
    return await require_kind_by_id(db, kind_id)


async def delete_kind(db: AsyncSession, kind_id: UUID) -> None:
    """Физически удалить вид уведомления (каскадно связанные записи)."""
    entity = await require_kind_by_id(db, kind_id)
    await repo.delete_kind(db, entity)


async def create_payload(db: AsyncSession, data: PayloadCreate) -> PayloadResponse:
    """Создать уведомление (изображение — отдельным эндпоинтом)."""
    await require_kind_by_id(db, data.kind_id)
    entity = NotificationPayload(
        kind_id=data.kind_id,
        title=data.title.strip(),
        body=data.body.strip(),
        is_active=data.is_active,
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
    """Сохранить файл в notification_files и привязать к уведомлению."""
    payload = await require_payload_by_id(db, payload_id)
    if not content:
        raise DomainValidationError("Пустой файл")
    try:
        normalized_type = normalize_payload_attachment(
            content=content,
            content_type=content_type,
            original_name=original_name,
        )
    except ValueError as exc:
        raise DomainValidationError(str(exc)) from exc
    old_file_id = payload.file_id
    file_entity = NotificationFile(
        content=content,
        content_type=normalized_type,
        checksum=hashlib.sha256(content).hexdigest(),
        original_name=original_name,
    )
    file_entity = await repo.create_file(db, file_entity)
    payload.file_id = file_entity.id
    await flush_entity(db)
    if old_file_id is not None:
        old_file = await repo.get_file_by_id(db, old_file_id)
        if old_file is not None:
            await repo.delete_file(db, old_file)
    refreshed = await require_payload_by_id(db, payload_id)
    return payload_to_response(refreshed)


async def clear_payload_image(db: AsyncSession, payload_id: UUID) -> PayloadResponse:
    """Открепить вложение от уведомления и удалить файл."""
    payload = await require_payload_by_id(db, payload_id)
    old_file_id = payload.file_id
    if old_file_id is None:
        return payload_to_response(payload)
    payload.file_id = None
    await flush_entity(db)
    old_file = await repo.get_file_by_id(db, old_file_id)
    if old_file is not None:
        await repo.delete_file(db, old_file)
    refreshed = await require_payload_by_id(db, payload_id)
    return payload_to_response(refreshed)


async def update_payload(db: AsyncSession, payload_id: UUID, data: PayloadUpdate) -> PayloadResponse:
    """Обновить уведомление."""
    entity = await require_payload_by_id(db, payload_id)
    fields = data.model_dump(exclude_unset=True)
    if "title" in fields and data.title is not None:
        entity.title = data.title.strip()
    if "body" in fields and data.body is not None:
        entity.body = data.body.strip()
    if "is_active" in fields and data.is_active is not None:
        entity.is_active = data.is_active
    await flush_entity(db)
    refreshed = await require_payload_by_id(db, payload_id)
    return payload_to_response(refreshed)


async def delete_payload(db: AsyncSession, payload_id: UUID) -> None:
    """Физически удалить уведомление и связанный файл, если он есть."""
    entity = await require_payload_by_id(db, payload_id)
    file_id = entity.file_id
    await repo.delete_payload(db, entity)
    if file_id is not None:
        file_entity = await repo.get_file_by_id(db, file_id)
        if file_entity is not None:
            await repo.delete_file(db, file_entity)


async def create_schedule(db: AsyncSession, data: ScheduleCreate) -> NotificationSchedule:
    """Создать расписание для конкретного уведомления."""
    await require_payload_by_id(db, data.payload_id)
    if data.mode == ScheduleMode.FIXED_TIMES.value:
        if not data.fixed_times:
            raise DomainValidationError("Для fixed_times нужен непустой список времён")
        for item in data.fixed_times:
            _parse_hhmm(item)
    if data.mode == ScheduleMode.INTERVAL.value and not data.interval_minutes:
        raise DomainValidationError("Для interval нужен interval_minutes")
    entity = NotificationSchedule(
        payload_id=data.payload_id,
        mode=data.mode,
        fixed_times=list(data.fixed_times),
        interval_minutes=data.interval_minutes,
        workdays_only=data.workdays_only,
        work_start=data.work_start,
        work_end=data.work_end,
        is_active=data.is_active,
    )
    created = await repo.create_schedule(db, entity)
    return await require_schedule_by_id(db, created.id)


async def update_schedule(db: AsyncSession, schedule_id: UUID, data: ScheduleUpdate) -> NotificationSchedule:
    """Обновить расписание."""
    entity = await require_schedule_by_id(db, schedule_id)
    fields = data.model_dump(exclude_unset=True)
    if "payload_id" in fields and data.payload_id is not None:
        await require_payload_by_id(db, data.payload_id)
        entity.payload_id = data.payload_id
    mode = data.mode if "mode" in fields and data.mode is not None else entity.mode
    fixed_times = (
        data.fixed_times if "fixed_times" in fields and data.fixed_times is not None else list(entity.fixed_times)
    )
    interval_minutes = data.interval_minutes if "interval_minutes" in fields else entity.interval_minutes
    if mode == ScheduleMode.FIXED_TIMES.value:
        if not fixed_times:
            raise DomainValidationError("Для fixed_times нужен непустой список времён")
        for item in fixed_times:
            _parse_hhmm(item)
    if mode == ScheduleMode.INTERVAL.value and not interval_minutes:
        raise DomainValidationError("Для interval нужен interval_minutes")
    if "mode" in fields and data.mode is not None:
        entity.mode = data.mode
    if "fixed_times" in fields and data.fixed_times is not None:
        entity.fixed_times = list(data.fixed_times)
    if "interval_minutes" in fields:
        entity.interval_minutes = data.interval_minutes
    if "workdays_only" in fields and data.workdays_only is not None:
        entity.workdays_only = data.workdays_only
    if "work_start" in fields:
        entity.work_start = data.work_start
    if "work_end" in fields:
        entity.work_end = data.work_end
    if "is_active" in fields and data.is_active is not None:
        entity.is_active = data.is_active
    await flush_entity(db)
    return await require_schedule_by_id(db, schedule_id)


async def delete_schedule(db: AsyncSession, schedule_id: UUID) -> None:
    """Физически удалить расписание."""
    entity = await require_schedule_by_id(db, schedule_id)
    await repo.delete_schedule(db, entity)


async def create_exclusion(db: AsyncSession, data: ExclusionCreate) -> NotificationExclusion:
    """Создать исключение."""
    if data.kind_id is not None:
        await require_kind_by_id(db, data.kind_id)
    entity = NotificationExclusion(
        kind_id=data.kind_id,
        username=data.username.strip() if data.username else None,
        hostname=data.hostname.strip() if data.hostname else None,
        reason=data.reason,
        is_active=data.is_active,
    )
    return await repo.create_exclusion(db, entity)


async def update_exclusion(db: AsyncSession, exclusion_id: UUID, data: ExclusionUpdate) -> NotificationExclusion:
    """Обновить исключение."""
    entity = await require_exclusion_by_id(db, exclusion_id)
    fields = data.model_dump(exclude_unset=True)
    if "kind_id" in fields:
        if data.kind_id is not None:
            await require_kind_by_id(db, data.kind_id)
        entity.kind_id = data.kind_id
    if "username" in fields:
        entity.username = data.username.strip() if data.username else None
    if "hostname" in fields:
        entity.hostname = data.hostname.strip() if data.hostname else None
    if "reason" in fields:
        entity.reason = data.reason
    if "is_active" in fields and data.is_active is not None:
        entity.is_active = data.is_active
    await flush_entity(db)
    return await require_exclusion_by_id(db, exclusion_id)


async def delete_exclusion(db: AsyncSession, exclusion_id: UUID) -> None:
    """Физически удалить исключение."""
    entity = await require_exclusion_by_id(db, exclusion_id)
    await repo.delete_exclusion(db, entity)


async def _try_create_delivery(db: AsyncSession, entity: NotificationDelivery) -> NotificationDelivery | None:
    """Создать доставку; при гонке по unique-ключу вернуть None."""
    try:
        async with db.begin_nested():
            return await repo.create_delivery(db, entity)
    except IntegrityError:
        return None


def _is_excluded(
    exclusions: list[NotificationExclusion],
    *,
    kind_id: UUID,
    username: str,
    hostname: str,
) -> bool:
    relevant = [ex for ex in exclusions if ex.kind_id is None or ex.kind_id == kind_id]
    return any(exclusion_matches(ex, username=username, hostname=hostname) for ex in relevant)


async def register_agent(db: AsyncSession, data: AgentRegisterRequest) -> AgentRegisterResponse:
    """Зарегистрировать или обновить callback агента и вернуть pending."""
    now = now_local()
    callback = data.callback_base_url.strip().rstrip("/")
    if not (callback.startswith("http://") or callback.startswith("https://")):
        raise DomainValidationError("callback_base_url должен начинаться с http:// или https://")
    kinds = [code.strip() for code in data.kinds if code.strip()]
    existing = await repo.get_registration_by_user_host(
        db,
        username=data.username.strip(),
        hostname=data.hostname.strip(),
        include_deleted=True,
    )
    if existing is None:
        entity = AgentRegistration(
            username=data.username.strip(),
            hostname=data.hostname.strip(),
            callback_base_url=callback,
            kinds=kinds,
            last_seen_at=now,
        )
        entity = await repo.create_registration(db, entity)
    else:
        # После dpkg старый процесс мог успеть soft_delete — оживляем ту же строку.
        # is_disabled не трогаем: ручная блокировка из UI переживает register.
        existing.deleted_at = None
        existing.callback_base_url = callback
        existing.kinds = kinds
        existing.last_seen_at = now
        await flush_entity(db)
        await refresh_entity(db, existing)
        entity = existing

    await ack_expired_open_deliveries(db, now=now)
    pending_items: list[AgentDeliveryItem] = []
    if not entity.is_disabled:
        # Pending за PENDING_DELIVERY_TTL_HOURS — иначе при reregister=5 мин и авто-ack=5 мин
        # агент без webhook почти никогда ничего не заберёт.
        pending_hours = max(1, int(settings.PENDING_DELIVERY_TTL_HOURS))
        since = now - timedelta(hours=pending_hours)
        pending_rows = await repo.list_pending_deliveries_for_agent(
            db,
            username=entity.username,
            hostname=entity.hostname,
            since=since,
        )
        for row in pending_rows:
            if row.kind is None or row.payload is None:
                continue
            if row.kind.deleted_at is not None or not row.kind.is_active:
                continue
            if row.payload.deleted_at is not None or not row.payload.is_active:
                continue
            if not _agent_interested(entity, row.kind.code):
                continue
            pending_items.append(_delivery_item(kind=row.kind, payload=row.payload, delivery=row))
    logger.info("agent register: hostname={}", entity.hostname)
    return AgentRegisterResponse(
        id=entity.id,
        username=entity.username,
        hostname=entity.hostname,
        callback_base_url=entity.callback_base_url,
        kinds=list(entity.kinds or []),
        last_seen_at=entity.last_seen_at,
        pending=pending_items,
        server_time=now,
    )


async def unregister_agent(db: AsyncSession, data: AgentUnregisterRequest) -> None:
    """Мягко удалить регистрацию агента.

    Без last_seen_at не удаляем (старый агент при dpkg/pkill иначе сносит запись до register нового).
    Если last_seen в БД новее — уже перерегистрировался другой процесс.
    """
    if data.last_seen_at is None:
        return
    existing = await repo.get_registration_by_user_host(
        db,
        username=data.username.strip(),
        hostname=data.hostname.strip(),
    )
    if existing is None:
        return
    if existing.last_seen_at > data.last_seen_at:
        return
    existing.soft_delete()
    await flush_entity(db)


async def ack_deliveries(db: AsyncSession, data: AgentAckRequest) -> AgentAckResponse:
    """Пометить доставки как показанные (после pending из register)."""
    now = now_local()
    rows = await repo.get_deliveries_by_ids(db, data.delivery_ids)
    acked = 0
    for row in rows:
        if row.acked_at is None:
            row.acked_at = now
            acked += 1
    if acked:
        await flush_entity(db)
    return AgentAckResponse(acked=acked)


def _agent_is_online(registration: AgentRegistration, now: datetime) -> bool:
    """Проверить, что агент недавно выходил на связь (register)."""
    grace = max(60, int(settings.AGENT_ONLINE_GRACE_SECONDS))
    return registration.last_seen_at >= now - timedelta(seconds=grace)


async def ack_expired_open_deliveries(db: AsyncSession, *, now: datetime | None = None) -> int:
    """Закрыть доставки старше PENDING_DELIVERY_TTL_HOURS (агент так и не забрал/не ack)."""
    current = now if now is not None else now_local()
    hours = max(1, int(settings.PENDING_DELIVERY_TTL_HOURS))
    cutoff = current - timedelta(hours=hours)
    return await repo.ack_deliveries_created_before(db, cutoff=cutoff, acked_at=current)


async def _fan_out_to_registrations(
    db: AsyncSession,
    *,
    kind: NotificationKind,
    payload: NotificationPayload,
    event_key: str,
    slot_at: datetime,
    priority: str,
    now: datetime,
    match_agent_kinds: bool = True,
) -> tuple[int, int, int]:
    """Создать доставки и пушить webhook. Вернуть (targeted, delivered, pending)."""
    await ack_expired_open_deliveries(db, now=now)
    registrations = await repo.list_active_registrations(db)
    exclusions = await repo.list_active_exclusions_for_kinds(db, [kind.id])
    open_since = now - timedelta(seconds=max(1, int(settings.OPEN_DELIVERY_TTL_SECONDS)))
    open_rows = await repo.list_open_deliveries_for_payload(
        db,
        kind_id=kind.id,
        payload_id=payload.id,
        since=open_since,
    )
    # Одна запись на агента: берём самую новую незакрытую (уже отсортировано desc).
    open_by_agent: dict[tuple[str, str], NotificationDelivery] = {}
    for row in open_rows:
        key = (row.username, row.hostname)
        if key not in open_by_agent:
            open_by_agent[key] = row

    targeted = 0
    delivered = 0
    pending = 0
    push_jobs: list[tuple[AgentRegistration, NotificationDelivery]] = []

    for registration in registrations:
        # Срочная рассылка (match_agent_kinds=False) — всем активным агентам, не только по kinds.
        if match_agent_kinds and not _agent_interested(registration, kind.code):
            continue
        if _is_excluded(
            exclusions,
            kind_id=kind.id,
            username=registration.username,
            hostname=registration.hostname,
        ):
            continue
        targeted += 1
        agent_key = (registration.username, registration.hostname)
        # Пока окно не закрыто — новую доставку не создаём и повторно не пушим.
        if agent_key in open_by_agent:
            delivered += 1
            continue
        delivery = NotificationDelivery(
            kind_id=kind.id,
            payload_id=payload.id,
            username=registration.username,
            hostname=registration.hostname,
            event_key=event_key,
            slot_at=slot_at,
            delivered_at=now,
            acked_at=None,
            priority=priority,
        )
        created = await _try_create_delivery(db, delivery)
        if created is None:
            existing = await repo.get_delivery_by_event(
                db,
                kind_id=kind.id,
                username=registration.username,
                hostname=registration.hostname,
                event_key=event_key,
            )
            if existing is not None and existing.acked_at is not None:
                delivered += 1
            else:
                pending += 1
            continue
        # «Мёртвый» агент: строку создаём (придёт через pending), webhook не долбим.
        if not _agent_is_online(registration, now):
            pending += 1
            continue
        push_jobs.append((registration, created))

    if push_jobs:
        webhook_items = [
            (
                registration.callback_base_url,
                _webhook_payload(_delivery_item(kind=kind, payload=payload, delivery=delivery)),
            )
            for registration, delivery in push_jobs
        ]
        results = await post_agent_notify_many(webhook_items)
        for ok in results:
            if ok:
                delivered += 1
            else:
                pending += 1
    return targeted, delivered, pending


async def purge_old_deliveries(db: AsyncSession) -> int:
    """Удалить доставки старше DELIVERY_RETENTION_DAYS. Вернуть число удалённых строк."""
    days = max(1, int(settings.DELIVERY_RETENTION_DAYS))
    cutoff = now_local() - timedelta(days=days)
    deleted = await repo.delete_deliveries_older_than(db, cutoff=cutoff)
    if deleted:
        logger.info("delivery purge: удалено {} строк старше {}", deleted, cutoff.isoformat(sep=" "))
    return deleted


async def create_broadcast(db: AsyncSession, data: BroadcastCreate) -> BroadcastResponse:
    """Создать срочную рассылку и пушить webhook всем подходящим агентам."""
    now = now_local()
    slot_at = now.replace(second=0, microsecond=0)
    kind = await require_kind_by_code(db, data.kind_code)
    if not kind.is_active:
        raise DomainValidationError(f"Вид {kind.code!r} неактивен")
    if data.payload_id is not None:
        payload = await require_payload_by_id(db, data.payload_id)
        if payload.kind_id != kind.id:
            raise DomainValidationError("Уведомление не принадлежит указанному виду")
        if not payload.is_active:
            raise DomainValidationError("Уведомление неактивно")
    else:
        payloads = await repo.list_active_payloads_for_kinds(db, [kind.id])
        if not payloads:
            raise DomainValidationError(f"Нет активного уведомления для вида {kind.code!r}")
        payload = payloads[0]
    priority = (data.priority or "urgent").strip() or "urgent"
    event_key = f"broadcast:{uuid4()}"

    async def _broadcast() -> tuple[int, int, int]:
        return await _fan_out_to_registrations(
            db,
            kind=kind,
            payload=payload,
            event_key=event_key,
            slot_at=slot_at,
            priority=priority,
            now=now,
            match_agent_kinds=False,
        )

    result = await run_fanout_exclusive(
        _broadcast,
        wait=True,
        label=f"broadcast:{kind.code}",
    )
    targeted, delivered, pending = result if result is not None else (0, 0, 0)
    return BroadcastResponse(
        event_key=event_key,
        kind_code=kind.code,
        targeted=targeted,
        delivered=delivered,
        pending=pending,
        server_time=now,
    )


async def run_schedule_tick(db: AsyncSession) -> int:
    """Прогнать активные расписания и пушить webhook для текущего минутного слота."""

    async def _tick() -> int:
        now = now_local()
        slot_at = now.replace(second=0, microsecond=0)
        event_key = _slot_event_key(slot_at)
        schedules = await repo.list_active_schedules_with_payload(db)
        pushed = 0
        for schedule in schedules:
            if not schedule_matches(schedule, now):
                continue
            payload = schedule.payload
            if payload is None or payload.deleted_at is not None or not payload.is_active:
                continue
            kind = payload.kind
            if kind is None or kind.deleted_at is not None or not kind.is_active:
                continue
            _targeted, delivered, _pending = await _fan_out_to_registrations(
                db,
                kind=kind,
                payload=payload,
                event_key=f"{event_key}:{payload.id}",
                slot_at=slot_at,
                priority="normal",
                now=now,
            )
            pushed += delivered
        return pushed

    result = await run_fanout_exclusive(_tick, wait=False, label="schedule-tick")
    return result if result is not None else 0


async def list_kinds(db: AsyncSession, *, active_only: bool = False) -> list[NotificationKind]:
    """Вернуть список видов."""
    return await repo.list_kinds(db, active_only=active_only)


async def list_payloads(db: AsyncSession, kind_id: UUID | None = None) -> list[PayloadResponse]:
    """Вернуть список уведомлений с метаданными файла."""
    items = await repo.list_payloads(db, kind_id=kind_id)
    return [payload_to_response(item) for item in items]


async def list_schedules(
    db: AsyncSession,
    kind_id: UUID | None = None,
    payload_id: UUID | None = None,
) -> list[NotificationSchedule]:
    """Вернуть список расписаний."""
    return await repo.list_schedules(db, kind_id=kind_id, payload_id=payload_id)


async def list_exclusions(db: AsyncSession) -> list[NotificationExclusion]:
    """Вернуть список исключений."""
    return await repo.list_exclusions(db)


async def get_file_content(db: AsyncSession, file_id: UUID) -> tuple[bytes, str]:
    """Вернуть байты файла и content-type."""
    file_entity = await require_file_by_id(db, file_id, with_content=True)
    return file_entity.content, file_entity.content_type
