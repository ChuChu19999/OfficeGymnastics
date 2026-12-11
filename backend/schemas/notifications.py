from __future__ import annotations
from datetime import datetime, time
from typing import Annotated
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from models.notification import ExclusionMode, ScheduleMode
from schemas.common import make_enum_validator

ScheduleModeField = Annotated[str, make_enum_validator(ScheduleMode)]
ExclusionModeField = Annotated[str, make_enum_validator(ExclusionMode)]


class PayloadCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "title": "Производственная гимнастика",
                    "body": "Пора сделать производственную гимнастику!",
                    "is_active": True,
                }
            ]
        }
    )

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
    exclusion_mode: ExclusionModeField = Field(
        default=ExclusionMode.EXCLUDE.value,
        description=(
            "Режим исключения: exclude — уведомление получат все, кроме людей из списка; "
            "include_only — уведомление получат только люди из списка."
        ),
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
    exclusion_mode: ExclusionModeField | None = Field(
        default=None,
        description=("Новый режим исключения: exclude или include_only. Не передавайте поле, если менять не нужно."),
    )


class PayloadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(
        description="Идентификатор уведомления. Нужен, чтобы загрузить изображение или выбрать в рассылке."
    )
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
    exclusion_mode: str = Field(
        description=(
            "Режим исключения: exclude — уведомление получат все, кроме людей из списка; "
            "include_only — уведомление получат только люди из списка."
        ),
    )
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
        description="Время показа через список, например 10:00, 12:30 (для mode = fixed_times). Для interval — пустой список.",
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
        description="Новое время показа для fixed_times. Не передавайте поле, если менять не нужно.",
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
    fixed_times: list[str] = Field(description="Время показа (для fixed_times).")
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
                    "payload_id": "22222222-2222-2222-2222-222222222222",
                    "username": None,
                    "hostname": None,
                    "reason": "Отпуск",
                }
            ]
        }
    )

    payload_id: UUID | None = Field(
        default=None,
        description="На какое уведомление не слать. Пусто — не слать все уведомления.",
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


class ExclusionUpdate(BaseModel):
    payload_id: UUID | None = Field(
        default=None,
        description="Новое уведомление (пустое значение в PATCH не сбрасывает — передайте явно null).",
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


class ExclusionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(description="Идентификатор исключения.")
    payload_id: UUID | None = Field(description="На какое уведомление; пусто — на все.")
    username: str | None = Field(description="Логин пользователя; пусто — любой.")
    hostname: str | None = Field(description="Имя компьютера; пусто — любой.")
    reason: str | None = Field(description="Причина исключения.")
    created_at: datetime = Field(description="Когда создали.")
    updated_at: datetime = Field(description="Когда меняли последний раз.")


class AgentDeliveryItem(BaseModel):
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


class AgentRegisterResponse(BaseModel):
    id: UUID = Field(description="Идентификатор регистрации.")
    username: str = Field(description="Логин на ПК.")
    hostname: str = Field(description="Имя компьютера.")
    callback_base_url: str = Field(description="Адрес, куда шлём уведомления.")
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
                    "payload_id": "22222222-2222-2222-2222-222222222222",
                    "priority": "urgent",
                }
            ]
        }
    )

    payload_id: UUID = Field(
        description="Какое уведомление разослать сразу на все рабочие места.",
    )
    priority: str = Field(
        default="urgent",
        description="Важность: urgent — срочно всем; normal — как обычное напоминание.",
    )


class BroadcastResponse(BaseModel):
    event_key: str = Field(description="Номер этой рассылки (чтобы не продублировать одно и то же).")
    payload_id: UUID = Field(description="Какое уведомление разослали.")
    targeted: int = Field(description="Скольким компьютерам пытались отправить.")
    delivered: int = Field(
        description="Сколько агентов приняли webhook (новая доставка или повтор незакрытого того же уведомления).",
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
