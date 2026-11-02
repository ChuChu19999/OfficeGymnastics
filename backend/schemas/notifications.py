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
        description=(
            "Короткое имя вида латиницей, без пробелов. По нему система и программа на ПК "
            "понимают, о чём речь. Примеры: office_gymnastics (гимнастика), rocket_alert (ракетная опасность). "
            "Должно быть уникальным. Потом его уже не меняют."
        ),
        examples=["office_gymnastics", "rocket_alert"],
    )
    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Название по-русски, которое видят люди. Пример: «Производственная гимнастика».",
        examples=["Производственная гимнастика"],
    )
    description: str | None = Field(
        default=None,
        description="Пояснение для себя/коллег. На экран сотрудника не показывается. Можно не заполнять.",
    )
    is_active: bool = Field(
        default=True,
        description="Включён ли этот вид. Выключенный — сотрудникам не уходит.",
    )


class KindUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Новое русское название. Не передавайте поле, если менять не нужно.",
    )
    description: str | None = Field(
        default=None,
        description="Новое пояснение для админов. Не передавайте поле, если менять не нужно.",
    )
    is_active: bool | None = Field(
        default=None,
        description="Включить или выключить вид. Не передавайте поле, если менять не нужно.",
    )


class KindResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор вида.")
    code: str = Field(
        description="Короткое имя вида латиницей (office_gymnastics, rocket_alert). По нему ищут вид в программе на ПК и в срочной рассылке.",
    )
    name: str = Field(description="Название по-русски.")
    description: str | None = Field(description="Пояснение для админов. Может быть пустым.")
    is_active: bool = Field(description="Включён ли вид.")
    created_at: datetime = Field(description="Дата и время создания.")
    updated_at: datetime = Field(description="Дата и время последнего изменения.")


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

    kind_id: UUID = Field(description="К какому виду относится текст. Берите id из списка видов.")
    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Заголовок всплывающего окна на экране сотрудника.",
    )
    body: str = Field(
        ...,
        min_length=1,
        description="Текст, который увидит сотрудник.",
    )
    is_active: bool = Field(
        default=True,
        description="Можно ли показывать этот текст. Выключенный текст система не берёт.",
    )
    valid_from: datetime | None = Field(
        default=None,
        description="С какой даты и времени текст действует. Пусто — без ограничения «с».",
    )
    valid_to: datetime | None = Field(
        default=None,
        description="До какой даты и времени текст действует. Пусто — без ограничения «до».",
    )


class PayloadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор текста. Нужен, чтобы загрузить картинку или выбрать текст в рассылке.")
    kind_id: UUID = Field(description="К какому виду привязан этот текст.")
    file_id: UUID | None = Field(description="Идентификатор картинки, если её загрузили. Иначе пусто.")
    title: str = Field(description="Заголовок на экране.")
    body: str = Field(description="Текст на экране.")
    file_content_type: str | None = Field(
        description="Тип файла картинки, например image/png. Пусто, если картинки нет."
    )
    file_checksum: str | None = Field(
        description="Контрольная сумма картинки — чтобы программа на ПК не качала одно и то же повторно."
    )
    has_file: bool = Field(default=False, description="Есть ли картинка у этого текста.")
    is_active: bool = Field(description="Можно ли показывать этот текст.")
    valid_from: datetime | None = Field(description="С какого момента действует. Пусто — без ограничения.")
    valid_to: datetime | None = Field(description="До какого момента действует. Пусто — без ограничения.")
    preview_url: str = Field(
        description="Ссылка на превью в браузере. Откройте в новой вкладке, чтобы увидеть, как выглядит уведомление.",
    )
    created_at: datetime = Field(description="Когда создали.")
    updated_at: datetime = Field(description="Когда меняли последний раз.")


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

    kind_id: UUID = Field(description="Для какого вида это расписание. Берите id из списка видов.")
    mode: ScheduleModeField = Field(
        ...,
        description=(
            "Как считать время показа: fixed_times — в конкретные часы из списка; interval — регулярно каждые N минут."
        ),
        examples=["fixed_times"],
    )
    fixed_times: list[str] = Field(
        default_factory=list,
        description="Если mode = fixed_times: во сколько показывать, например 10:00, 12:30. Если interval — оставьте пустым списком.",
        examples=[["10:00", "12:30", "15:00", "17:00"]],
    )
    interval_minutes: int | None = Field(
        default=None,
        ge=1,
        description="Если mode = interval: каждые сколько минут показывать. Для fixed_times не нужно.",
    )
    workdays_only: bool = Field(
        default=True,
        description="Только по будням (пн–пт). Выключите, если нужно и в выходные.",
    )
    work_start: time | None = Field(
        default=None,
        description="С какого времени дня можно показывать. Для interval отсюда же начинается отсчёт. Можно не указывать.",
        examples=["09:00:00"],
    )
    work_end: time | None = Field(
        default=None,
        description="До какого времени дня можно показывать. Можно не указывать.",
        examples=["18:00:00"],
    )
    is_active: bool = Field(
        default=True,
        description="Включено ли это расписание.",
    )


class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор расписания.")
    kind_id: UUID = Field(description="К какому виду относится.")
    mode: str = Field(description="fixed_times — в заданные часы; interval — каждые N минут.")
    fixed_times: list[str] = Field(description="Список времён показа (для fixed_times).")
    interval_minutes: int | None = Field(description="Интервал в минутах (для interval).")
    workdays_only: bool = Field(description="Только будни.")
    work_start: time | None = Field(description="Начало дня для показа.")
    work_end: time | None = Field(description="Конец дня для показа.")
    is_active: bool = Field(description="Включено ли расписание.")
    created_at: datetime = Field(description="Когда создали.")
    updated_at: datetime = Field(description="Когда меняли последний раз.")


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
        description="На какой вид не слать. Пусто — не слать все виды.",
    )
    username: str | None = Field(
        default=None,
        max_length=255,
        description="Логин сотрудника в Windows/Linux. Пусто — любой человек.",
    )
    hostname: str | None = Field(
        default=None,
        max_length=255,
        description="Имя компьютера. Пусто — любой компьютер.",
    )
    date_from: date | None = Field(
        default=None,
        description="С какой даты не слать. Пусто — без начала периода.",
    )
    date_to: date | None = Field(
        default=None,
        description="По какую дату не слать. Пусто — без конца периода.",
    )
    reason: str | None = Field(
        default=None,
        max_length=255,
        description="Зачем исключили (для себя). Сотрудник это не видит.",
    )
    is_active: bool = Field(
        default=True,
        description="Действует ли исключение сейчас.",
    )


class ExclusionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор исключения.")
    kind_id: UUID | None = Field(description="На какой вид; пусто — на все.")
    username: str | None = Field(description="Логин сотрудника; пусто — любой.")
    hostname: str | None = Field(description="Имя компьютера; пусто — любой.")
    date_from: date | None = Field(description="Начало периода.")
    date_to: date | None = Field(description="Конец периода.")
    reason: str | None = Field(description="Зачем создали исключение.")
    is_active: bool = Field(description="Действует ли сейчас.")
    created_at: datetime = Field(description="Когда создали.")
    updated_at: datetime = Field(description="Когда меняли последний раз.")


class AgentDeliveryItem(BaseModel):
    kind_code: str = Field(description="Короткое имя вида (как в поле code у вида).")
    kind_name: str = Field(description="Русское название вида.")
    delivery_id: UUID = Field(description="Идентификатор этой доставки. Нужен, чтобы подтвердить показ.")
    payload_id: UUID = Field(description="Идентификатор текста уведомления.")
    title: str = Field(description="Заголовок на экране.")
    body: str = Field(description="Текст на экране.")
    image_url: str | None = Field(description="Ссылка на картинку, если есть.")
    image_checksum: str | None = Field(description="Контрольная сумма картинки для кэша на ПК.")
    slot_at: datetime = Field(description="На какое время пришлось это уведомление.")
    priority: str = Field(
        default="normal",
        description=(
            "Важность: normal — обычное (можно подождать, если уже что-то на экране); urgent — срочное, показать сразу."
        ),
    )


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

    username: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Логин пользователя на этом компьютере.",
    )
    hostname: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Имя компьютера.",
    )
    callback_base_url: str = Field(
        ...,
        min_length=1,
        max_length=512,
        description=("Адрес программы на ПК, куда сервер будет присылать уведомления. Пример: http://10.20.30.40:9876"),
    )
    kinds: list[str] = Field(
        default_factory=list,
        description=("Какие виды принимать (значения code). Пустой список — принимать всё."),
        examples=[["office_gymnastics", "rocket_alert"]],
    )


class AgentRegisterResponse(BaseModel):
    id: UUID = Field(description="Идентификатор регистрации.")
    username: str = Field(description="Логин на ПК.")
    hostname: str = Field(description="Имя компьютера.")
    callback_base_url: str = Field(description="Адрес, куда шлём уведомления.")
    kinds: list[str] = Field(description="Какие виды принимает этот ПК. Пусто — все.")
    last_seen_at: datetime = Field(description="Когда программа на ПК последний раз отметилась.")
    pending: list[AgentDeliveryItem] = Field(
        description="Что не успели доставить, пока компьютер был выключен — показать сейчас.",
    )
    server_time: datetime = Field(description="Текущее время на сервере.")


class AgentUnregisterRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255, description="Логин на ПК.")
    hostname: str = Field(..., min_length=1, max_length=255, description="Имя компьютера.")


class AgentAckRequest(BaseModel):
    delivery_ids: list[UUID] = Field(
        ...,
        min_length=1,
        description="Какие доставки сотрудник закрыл (или дубли, которые не нужно показывать снова).",
    )


class AgentAckResponse(BaseModel):
    acked: int = Field(description="Сколько доставок отметили как закрытые.")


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
        description=(
            "Какой вид разослать — его короткое имя (code), не id. "
            "Пример: rocket_alert. Уйдёт сразу на все включённые компьютеры."
        ),
    )
    payload_id: UUID | None = Field(
        default=None,
        description="Какой именно текст взять. Пусто — первый подходящий текст этого вида.",
    )
    priority: str = Field(
        default="urgent",
        description="Важность: urgent — срочно всем; normal — как обычное напоминание.",
    )


class BroadcastResponse(BaseModel):
    event_key: str = Field(description="Номер этой рассылки (чтобы не продублировать одно и то же).")
    kind_code: str = Field(description="Какой вид разослали.")
    targeted: int = Field(description="Скольким компьютерам пытались отправить.")
    delivered: int = Field(
        description="Сколько агентов приняли webhook (новая доставка или повтор незакрытого того же kind+payload).",
    )
    pending: int = Field(description="Сколько не приняли (выключены, нет сети и т.п.).")
    server_time: datetime = Field(description="Время на сервере в момент рассылки.")


class HealthResponse(BaseModel):
    status: str = Field(description="ok — всё в порядке; иначе есть проблемы с базой данных.")
    db_latency_ms: float | None = Field(
        default=None,
        description="Сколько миллисекунд отвечает база. Пусто — база недоступна.",
    )
