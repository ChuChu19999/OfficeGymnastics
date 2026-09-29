from __future__ import annotations
from datetime import date, datetime, time
from typing import Annotated
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from models.notification import ScheduleMode
from schemas.common import make_enum_validator

ScheduleModeField = Annotated[str, make_enum_validator(ScheduleMode)]


class KindCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "code": "office_gymnastics",
                    "name": "Производственная гимнастика",
                    "description": "Напоминания о разминке на рабочих местах",
                    "is_active": True,
                }
            ]
        }
    )

    code: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Уникальный машинный код вида. Агент фильтрует по этому коду (kinds).",
        examples=["office_gymnastics"],
    )
    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Человекочитаемое название вида.",
        examples=["Производственная гимнастика"],
    )
    description: str | None = Field(
        default=None,
        description="Необязательное описание для администраторов.",
    )
    is_active: bool = Field(
        default=True,
        description="Если false — вид не участвует в тиках агента.",
    )


class KindUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255, description="Новое название.")
    description: str | None = Field(
        default=None, description="Новое описание; null не очищает поле, передайте пустую строку при необходимости."
    )
    is_active: bool | None = Field(default=None, description="Включить/выключить вид.")


class KindResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор вида.")
    code: str = Field(description="Машинный код вида.")
    name: str = Field(description="Название.")
    description: str | None = Field(description="Описание.")
    is_active: bool = Field(description="Активен ли вид.")
    created_at: datetime
    updated_at: datetime


class PayloadCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "kind_id": "11111111-1111-1111-1111-111111111111",
                    "title": "Производственная гимнастика",
                    "body": "Пора сделать производственную гимнастику!",
                    "is_active": True,
                    "valid_from": None,
                    "valid_to": None,
                }
            ]
        }
    )

    kind_id: UUID = Field(description="UUID вида из POST/GET /kinds.")
    title: str = Field(..., min_length=1, max_length=255, description="Заголовок уведомления на экране.")
    body: str = Field(..., min_length=1, description="Текст уведомления.")
    is_active: bool = Field(default=True, description="Если false — этот текст не выбирается для показа.")
    valid_from: datetime | None = Field(
        default=None,
        description="С какого момента payload действует (локальное время). null — без ограничения.",
    )
    valid_to: datetime | None = Field(
        default=None,
        description="До какого момента payload действует. null — без ограничения.",
    )


class PayloadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор содержимого. Нужен для загрузки файла.")
    kind_id: UUID
    file_id: UUID | None = Field(description="Id файла в notification_files, если прикреплён.")
    title: str
    body: str
    file_content_type: str | None = Field(description="MIME файла, если прикреплён.")
    file_checksum: str | None = Field(description="SHA-256 файла для кэша агента.")
    has_file: bool = Field(default=False, description="Есть ли прикреплённый файл.")
    is_active: bool
    valid_from: datetime | None
    valid_to: datetime | None
    created_at: datetime
    updated_at: datetime


class ScheduleCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "kind_id": "11111111-1111-1111-1111-111111111111",
                    "mode": "fixed_times",
                    "fixed_times": ["10:00", "12:30", "15:00", "17:00"],
                    "interval_minutes": None,
                    "workdays_only": True,
                    "work_start": "09:00:00",
                    "work_end": "18:00:00",
                    "is_active": True,
                }
            ]
        }
    )

    kind_id: UUID = Field(description="UUID вида уведомлений.")
    mode: ScheduleModeField = Field(
        ...,
        description="fixed_times — в указанные HH:MM; interval — каждые N минут от work_start.",
        examples=["fixed_times"],
    )
    fixed_times: list[str] = Field(
        default_factory=list,
        description="Список времён HH:MM для mode=fixed_times. Для interval можно оставить [].",
        examples=[["10:00", "12:30", "15:00", "17:00"]],
    )
    interval_minutes: int | None = Field(
        default=None,
        ge=1,
        description="Шаг в минутах для mode=interval. Для fixed_times — null.",
    )
    workdays_only: bool = Field(default=True, description="Только пн–пт.")
    work_start: time | None = Field(
        default=None,
        description="Начало окна (включительно). Для interval — точка отсчёта слотов.",
        examples=["09:00:00"],
    )
    work_end: time | None = Field(
        default=None,
        description="Конец окна (не включая). null — без ограничения по концу дня.",
        examples=["18:00:00"],
    )
    is_active: bool = Field(default=True, description="Участвует ли расписание в тиках.")


class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind_id: UUID
    mode: str
    fixed_times: list[str]
    interval_minutes: int | None
    workdays_only: bool
    work_start: time | None
    work_end: time | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ExclusionCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "kind_id": "11111111-1111-1111-1111-111111111111",
                    "username": None,
                    "hostname": None,
                    "date_from": "2026-05-01",
                    "date_to": "2026-05-09",
                    "reason": "Майские праздники",
                    "is_active": True,
                }
            ]
        }
    )

    kind_id: UUID | None = Field(
        default=None,
        description="UUID вида. null — исключение на все виды.",
    )
    username: str | None = Field(
        default=None,
        max_length=255,
        description="Логин ОС. null — любой пользователь.",
    )
    hostname: str | None = Field(
        default=None,
        max_length=255,
        description="Имя ПК. null — любой хост.",
    )
    date_from: date | None = Field(default=None, description="Начало периода YYYY-MM-DD. null — без нижней границы.")
    date_to: date | None = Field(default=None, description="Конец периода YYYY-MM-DD. null — без верхней границы.")
    reason: str | None = Field(default=None, max_length=255, description="Комментарий для админа.")
    is_active: bool = Field(default=True, description="Действует ли исключение.")


class ExclusionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind_id: UUID | None
    username: str | None
    hostname: str | None
    date_from: date | None
    date_to: date | None
    reason: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AgentDeliveryItem(BaseModel):
    kind_code: str = Field(description="Код вида.")
    kind_name: str = Field(description="Название вида.")
    delivery_id: UUID = Field(description="Id записи доставки (идемпотентность события).")
    payload_id: UUID = Field(description="Id содержимого; для скачивания картинки.")
    title: str
    body: str
    image_url: str | None = Field(description="Относительный URL картинки, если есть.")
    image_checksum: str | None
    slot_at: datetime = Field(description="Минутный слот / время события.")
    priority: str = Field(default="normal", description="normal | urgent — urgent обходит gate на агенте.")


class AgentRegisterRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "username": "ivanov",
                    "hostname": "ws-ivanov",
                    "callback_base_url": "http://10.20.30.40:9876",
                    "kinds": ["office_gymnastics"],
                }
            ]
        }
    )

    username: str = Field(..., min_length=1, max_length=255, description="Логин ОС на рабочей станции.")
    hostname: str = Field(..., min_length=1, max_length=255, description="Имя хоста.")
    callback_base_url: str = Field(
        ...,
        min_length=1,
        max_length=512,
        description="Базовый URL агента для webhook, например http://10.20.30.40:9876",
    )
    kinds: list[str] = Field(
        default_factory=list,
        description="Коды kinds, которые агент принимает. Пустой список — все виды.",
    )


class AgentRegisterResponse(BaseModel):
    id: UUID = Field(description="Id регистрации.")
    username: str
    hostname: str
    callback_base_url: str
    kinds: list[str]
    last_seen_at: datetime
    pending: list[AgentDeliveryItem] = Field(
        description="Недоставленные (не ack) уведомления за TTL — показать сразу после старта."
    )
    server_time: datetime


class AgentUnregisterRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    hostname: str = Field(..., min_length=1, max_length=255)


class AgentAckRequest(BaseModel):
    delivery_ids: list[UUID] = Field(
        ...,
        min_length=1,
        description="Id доставок, которые агент успешно показал (pending с register).",
    )


class AgentAckResponse(BaseModel):
    acked: int = Field(description="Сколько доставок помечено как ack.")


class BroadcastCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "kind_code": "rocket_alert",
                    "payload_id": None,
                    "priority": "urgent",
                }
            ]
        }
    )

    kind_code: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Код вида (например rocket_alert). Должен существовать в notification_kinds.",
    )
    payload_id: UUID | None = Field(
        default=None,
        description="Конкретный payload. null — первый активный payload вида.",
    )
    priority: str = Field(
        default="urgent",
        description="Приоритет в webhook: urgent обходит gate на агенте.",
    )


class BroadcastResponse(BaseModel):
    event_key: str = Field(description="Ключ события для идемпотентности.")
    kind_code: str
    targeted: int = Field(description="Сколько агентов попало под рассылку.")
    delivered: int = Field(description="Сколько webhook вернули 200.")
    pending: int = Field(description="Сколько осталось без ack (offline / ошибка).")
    server_time: datetime


class HealthResponse(BaseModel):
    status: str = Field(description="ok | degraded | down — по доступности PostgreSQL.")
    db_latency_ms: float | None = Field(
        default=None,
        description="Время SELECT 1 в миллисекундах. null, если БД недоступна.",
    )
