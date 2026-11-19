from __future__ import annotations
from datetime import datetime, time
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
            "Код вида латиницей, без пробелов. По нему система и программа на ПК "
            "понимают, о чём речь. Примеры: office_gymnastics (гимнастика), rocket_alert (ракетная опасность). "
            "Должно быть уникальным. Потом его уже не меняют."
        ),
        examples=["office_gymnastics", "rocket_alert"],
    )
    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Название вида по-русски. Пример: «Производственная гимнастика».",
        examples=["Производственная гимнастика"],
    )
    description: str | None = Field(
        default=None,
        description="Описание для администраторов. На экран сотрудника не показывается. Можно не заполнять.",
    )
    is_active: bool = Field(
        default=True,
        description="Активен ли вид. Выключенный — сотрудникам не уходит.",
    )


class KindUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Новое название. Не передавайте поле, если менять не нужно.",
    )
    description: str | None = Field(
        default=None,
        description="Новое описание. Не передавайте поле, если менять не нужно.",
    )
    is_active: bool | None = Field(
        default=None,
        description="Активен ли вид. Не передавайте поле, если менять не нужно.",
    )


class KindResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор вида.")
    code: str = Field(
        description="Код вида латиницей (office_gymnastics, rocket_alert). По нему ищут вид в программе на ПК и в срочной рассылке.",
    )
    name: str = Field(description="Название вида.")
    description: str | None = Field(description="Описание. Может быть пустым.")
    is_active: bool = Field(description="Активен ли вид.")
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
                }
            ]
        }
    )

    kind_id: UUID = Field(description="К какому виду относится уведомление. Берите id из списка видов.")
    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Заголовок всплывающего окна на экране сотрудника.",
    )
    body: str = Field(
        ...,
        min_length=1,
        description="Текст уведомления, который увидит сотрудник.",
    )
    is_active: bool = Field(
        default=True,
        description="Активно ли уведомление. Выключенное система не берёт.",
    )


class PayloadUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Новый заголовок. Не передавайте поле, если менять не нужно.",
    )
    body: str | None = Field(
        default=None,
        min_length=1,
        description="Новый текст уведомления. Не передавайте поле, если менять не нужно.",
    )
    is_active: bool | None = Field(
        default=None,
        description="Активно ли уведомление. Не передавайте поле, если менять не нужно.",
    )


class PayloadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(
        description="Идентификатор уведомления. Нужен, чтобы загрузить изображение или выбрать в рассылке."
    )
    kind_id: UUID = Field(description="К какому виду привязано уведомление.")
    file_id: UUID | None = Field(description="Идентификатор вложения, если его загрузили. Иначе пусто.")
    title: str = Field(description="Заголовок на экране.")
    body: str = Field(description="Текст уведомления на экране.")
    file_content_type: str | None = Field(
        description="MIME вложения, например image/png или text/html. Пусто, если файла нет."
    )
    file_checksum: str | None = Field(
        description="Контрольная сумма вложения — чтобы агент не качал одно и то же повторно."
    )
    has_file: bool = Field(default=False, description="Есть ли вложение у этого уведомления.")
    is_active: bool = Field(description="Активно ли уведомление.")
    preview_url: str = Field(
        description="Ссылка на предпросмотр в браузере (макет тоста и вложение).",
    )
    created_at: datetime = Field(description="Когда создали.")
    updated_at: datetime = Field(description="Когда меняли последний раз.")


class ScheduleCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "payload_id": "22222222-2222-2222-2222-222222222222",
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

    payload_id: UUID = Field(description="Для какого уведомления это расписание. Берите id из списка уведомлений.")
    mode: ScheduleModeField = Field(
        ...,
        description=(
            "Режим расписания: fixed_times — в конкретные часы из списка; interval — регулярно каждые N минут."
        ),
        examples=["fixed_times"],
    )
    fixed_times: list[str] = Field(
        default_factory=list,
        description="Времена показа через список, например 10:00, 12:30 (для mode = fixed_times). Для interval — пустой список.",
        examples=[["10:00", "12:30", "15:00", "17:00"]],
    )
    interval_minutes: int | None = Field(
        default=None,
        ge=1,
        description="Интервал в минутах (для mode = interval). Для fixed_times не нужно.",
    )
    workdays_only: bool = Field(
        default=True,
        description="Только будни (пн–пт). Выключите, если нужно и в выходные.",
    )
    work_start: time | None = Field(
        default=None,
        description="Начало работы: с какого времени дня можно показывать. Для interval отсюда же начинается отсчёт.",
        examples=["09:00:00"],
    )
    work_end: time | None = Field(
        default=None,
        description="Конец работы: до какого времени дня можно показывать.",
        examples=["18:00:00"],
    )
    is_active: bool = Field(
        default=True,
        description="Активно ли расписание.",
    )


class ScheduleUpdate(BaseModel):
    payload_id: UUID | None = Field(
        default=None,
        description="Новое уведомление. Не передавайте поле, если менять не нужно.",
    )
    mode: ScheduleModeField | None = Field(
        default=None,
        description="Новый режим расписания: fixed_times или interval. Не передавайте поле, если менять не нужно.",
    )
    fixed_times: list[str] | None = Field(
        default=None,
        description="Новый список времён для fixed_times. Не передавайте поле, если менять не нужно.",
    )
    interval_minutes: int | None = Field(
        default=None,
        ge=1,
        description="Новый интервал в минутах для interval. Не передавайте поле, если менять не нужно.",
    )
    workdays_only: bool | None = Field(
        default=None,
        description="Только будни. Не передавайте поле, если менять не нужно.",
    )
    work_start: time | None = Field(
        default=None,
        description="Новое начало работы. Не передавайте поле, если менять не нужно.",
    )
    work_end: time | None = Field(
        default=None,
        description="Новый конец работы. Не передавайте поле, если менять не нужно.",
    )
    is_active: bool | None = Field(
        default=None,
        description="Активно ли расписание. Не передавайте поле, если менять не нужно.",
    )


class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор расписания.")
    payload_id: UUID = Field(description="К какому уведомлению относится.")
    mode: str = Field(description="Режим расписания: fixed_times — в заданные часы; interval — каждые N минут.")
    fixed_times: list[str] = Field(description="Времена показа (для fixed_times).")
    interval_minutes: int | None = Field(description="Интервал в минутах (для interval).")
    workdays_only: bool = Field(description="Только будни.")
    work_start: time | None = Field(description="Начало работы.")
    work_end: time | None = Field(description="Конец работы.")
    is_active: bool = Field(description="Активно ли расписание.")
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
                    "reason": "Отпуск",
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
        description="Логин пользователя. Пусто — любой человек.",
    )
    hostname: str | None = Field(
        default=None,
        max_length=255,
        description="Имя компьютера. Пусто — любой компьютер.",
    )
    reason: str | None = Field(
        default=None,
        max_length=255,
        description="Причина исключения (для администратора). Сотрудник это не видит.",
    )
    is_active: bool = Field(
        default=True,
        description="Активно ли исключение (действует постоянно).",
    )


class ExclusionUpdate(BaseModel):
    kind_id: UUID | None = Field(
        default=None,
        description="Новый вид (пустое значение в PATCH не сбрасывает — передайте явно null через JSON null при необходимости).",
    )
    username: str | None = Field(
        default=None,
        max_length=255,
        description="Новый логин пользователя. Не передавайте поле, если менять не нужно.",
    )
    hostname: str | None = Field(
        default=None,
        max_length=255,
        description="Новое имя компьютера. Не передавайте поле, если менять не нужно.",
    )
    reason: str | None = Field(
        default=None,
        max_length=255,
        description="Новая причина. Не передавайте поле, если менять не нужно.",
    )
    is_active: bool | None = Field(
        default=None,
        description="Активно ли исключение. Не передавайте поле, если менять не нужно.",
    )


class ExclusionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор исключения.")
    kind_id: UUID | None = Field(description="На какой вид; пусто — на все.")
    username: str | None = Field(description="Логин пользователя; пусто — любой.")
    hostname: str | None = Field(description="Имя компьютера; пусто — любой.")
    reason: str | None = Field(description="Причина исключения.")
    is_active: bool = Field(description="Активно ли исключение.")
    created_at: datetime = Field(description="Когда создали.")
    updated_at: datetime = Field(description="Когда меняли последний раз.")


class AgentDeliveryItem(BaseModel):
    kind_code: str = Field(description="Код вида (как в поле code у вида).")
    kind_name: str = Field(description="Название вида.")
    delivery_id: UUID = Field(description="Идентификатор этой доставки. Нужен, чтобы подтвердить показ.")
    payload_id: UUID = Field(description="Идентификатор уведомления.")
    title: str = Field(description="Заголовок на экране.")
    body: str = Field(description="Текст уведомления на экране.")
    image_url: str | None = Field(description="Ссылка на изображение, если есть.")
    image_checksum: str | None = Field(description="Контрольная сумма изображения для кэша на ПК.")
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
    last_seen_at: datetime | None = Field(
        default=None,
        description=(
            "last_seen_at из ответа register этого процесса. Если в БД значение новее — "
            "не удалять (уже перерегистрировался другой процесс)."
        ),
    )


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
            "Какой вид разослать — его код (code), не id. "
            "Пример: rocket_alert. Уйдёт сразу на все включённые компьютеры."
        ),
    )
    payload_id: UUID | None = Field(
        default=None,
        description="Какое именно уведомление разослать. Пусто — первое активное уведомление вида.",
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
        description="Сколько агентов приняли webhook (новая доставка или повтор незакрытого того же вида и уведомления).",
    )
    pending: int = Field(description="Сколько не приняли (выключены, нет сети и т.п.).")
    server_time: datetime = Field(description="Время на сервере в момент рассылки.")


class HealthResponse(BaseModel):
    status: str = Field(description="ok — всё в порядке; иначе есть проблемы с базой данных.")
    db_latency_ms: float | None = Field(
        default=None,
        description="Сколько миллисекунд отвечает база. Пусто — база недоступна.",
    )


class RegistrationUpdate(BaseModel):
    is_active: bool = Field(
        description="Разрешена ли доставка: False — ручная блокировка (is_disabled), register агента её не снимает."
    )


class RegistrationResponse(BaseModel):
    id: UUID = Field(description="Идентификатор регистрации.")
    username: str = Field(description="Логин на ПК (как в агенте).")
    hostname: str = Field(description="Имя компьютера.")
    callback_base_url: str = Field(description="Адрес callback (IP/URL агента).")
    last_seen_at: datetime = Field(description="Последняя активность агента.")
    created_at: datetime = Field(description="Когда запись добавлена.")
    is_active: bool = Field(
        description="Разрешена ли доставка (не заблокирована вручную). Не зависит от soft-delete агента."
    )
    employee_full_name: str = Field(description="ФИО из HR или статус (уволен / неизвестен).")
    employee_department: str | None = Field(description="Подразделение из HR.")
    employee_division: str | None = Field(description="Отдел из HR.")


class RegistrationListResponse(BaseModel):
    items: list[RegistrationResponse] = Field(description="Страница регистраций.")
    total: int = Field(description="Всего записей с учётом фильтров.")
    page: int = Field(description="Номер страницы (с 1).")
    page_size: int = Field(description="Размер страницы.")
