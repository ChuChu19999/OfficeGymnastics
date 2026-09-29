from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import Response
from core.deps import DbSession, require_agent_token
from core.responses import build_binary_response
from schemas.notifications import (
    AgentAckRequest,
    AgentAckResponse,
    AgentRegisterRequest,
    AgentRegisterResponse,
    AgentUnregisterRequest,
    BroadcastCreate,
    BroadcastResponse,
    ExclusionCreate,
    ExclusionResponse,
    HealthResponse,
    KindCreate,
    KindResponse,
    KindUpdate,
    PayloadCreate,
    PayloadResponse,
    ScheduleCreate,
    ScheduleResponse,
)
from services import health as health_svc, notifications as svc

router_v1 = APIRouter(prefix="/v1")


@router_v1.get(
    "/health",
    response_model=HealthResponse,
    summary="Проверка работоспособности",
    description="Проверяет доступность PostgreSQL (SELECT 1) и возвращает статус и задержку.",
)
async def health(db: DbSession) -> HealthResponse:
    return await health_svc.get_application_health(db)


@router_v1.get(
    "/kinds",
    response_model=list[KindResponse],
    summary="Список видов уведомлений",
    description="Вернуть все неудалённые виды (office_gymnastics и любые новые).",
)
async def list_kinds(db: DbSession):
    return await svc.list_kinds(db)


@router_v1.post(
    "/kinds",
    response_model=KindResponse,
    summary="Создать вид уведомления",
    description="Создать новый kind. code должен быть уникальным.",
)
async def create_kind(body: KindCreate, db: DbSession):
    return await svc.create_kind(db, body)


@router_v1.patch(
    "/kinds/{kind_id}",
    response_model=KindResponse,
    summary="Обновить вид уведомления",
    description="Частичное обновление названия, описания или флага is_active.",
)
async def update_kind(kind_id: UUID, body: KindUpdate, db: DbSession):
    return await svc.update_kind(db, kind_id, body)


@router_v1.get(
    "/payloads",
    response_model=list[PayloadResponse],
    summary="Список содержимого",
    description="Тексты уведомлений. Опционально фильтр по kind_id.",
)
async def list_payloads(
    db: DbSession,
    kind_id: Annotated[
        UUID | None,
        Query(description="Фильтр по UUID вида. Без параметра — все payload."),
    ] = None,
) -> list[PayloadResponse]:
    return await svc.list_payloads(db, kind_id=kind_id)


@router_v1.post(
    "/payloads",
    response_model=PayloadResponse,
    summary="Создать текстовое содержимое",
    description=(
        "Создать title/body для вида. Картинку загружают отдельно: POST /payloads/{id}/image (multipart, поле file)."
    ),
)
async def create_payload(body: PayloadCreate, db: DbSession) -> PayloadResponse:
    return await svc.create_payload(db, body)


@router_v1.post(
    "/payloads/{payload_id}/image",
    response_model=PayloadResponse,
    summary="Загрузить картинку для содержимого",
    description=(
        "Multipart/form-data, поле file — файл PNG/JPEG/WebP. "
        "В Swagger: кнопка выбора файла. Сначала создайте payload (POST /payloads)."
    ),
)
async def upload_payload_image(
    payload_id: UUID,
    db: DbSession,
    file: Annotated[UploadFile, File(description="Файл изображения PNG/JPEG/WebP")],
) -> PayloadResponse:
    content = await file.read()
    return await svc.set_payload_image(
        db,
        payload_id,
        content=content,
        content_type=file.content_type or "application/octet-stream",
        original_name=file.filename,
    )


@router_v1.get(
    "/schedules",
    response_model=list[ScheduleResponse],
    summary="Список расписаний",
)
async def list_schedules(
    db: DbSession,
    kind_id: Annotated[
        UUID | None,
        Query(description="Фильтр по UUID вида."),
    ] = None,
):
    return await svc.list_schedules(db, kind_id=kind_id)


@router_v1.post(
    "/schedules",
    response_model=ScheduleResponse,
    summary="Создать расписание",
    description="Задать when показывать уведомления для kind (fixed_times или interval).",
)
async def create_schedule(body: ScheduleCreate, db: DbSession):
    return await svc.create_schedule(db, body)


@router_v1.get(
    "/exclusions",
    response_model=list[ExclusionResponse],
    summary="Список исключений",
)
async def list_exclusions(db: DbSession):
    return await svc.list_exclusions(db)


@router_v1.post(
    "/exclusions",
    response_model=ExclusionResponse,
    summary="Создать исключение",
    description=(
        "Не слать уведомления при совпадении условий. Пустые username/hostname/даты означают «любой» по этому полю."
    ),
)
async def create_exclusion(body: ExclusionCreate, db: DbSession):
    return await svc.create_exclusion(db, body)


@router_v1.post(
    "/broadcasts",
    response_model=BroadcastResponse,
    summary="Срочная рассылка (webhook push)",
    description=(
        "Создать событие (например ракетная опасность) и сразу разослать POST /v1/notify "
        "всем зарегистрированным агентам с учётом kinds и exclusions."
    ),
)
async def create_broadcast(body: BroadcastCreate, db: DbSession) -> BroadcastResponse:
    return await svc.create_broadcast(db, body)


@router_v1.post(
    "/agents/register",
    response_model=AgentRegisterResponse,
    summary="Регистрация агента для webhook",
    description=(
        "Агент сообщает callback_base_url (http://IP:port). Сервер пушит уведомления туда. "
        "В ответе — pending (не ack за TTL)."
    ),
    dependencies=[Depends(require_agent_token)],
)
async def agents_register(body: AgentRegisterRequest, db: DbSession) -> AgentRegisterResponse:
    return await svc.register_agent(db, body)


@router_v1.post(
    "/agents/unregister",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Снять регистрацию агента",
    description="Мягкое удаление callback при выходе агента.",
    dependencies=[Depends(require_agent_token)],
)
async def agents_unregister(body: AgentUnregisterRequest, db: DbSession) -> None:
    await svc.unregister_agent(db, body)


@router_v1.post(
    "/agents/ack",
    response_model=AgentAckResponse,
    summary="Подтвердить показ pending",
    description="После register агент показывает pending и подтверждает delivery_ids.",
    dependencies=[Depends(require_agent_token)],
)
async def agents_ack(body: AgentAckRequest, db: DbSession) -> AgentAckResponse:
    return await svc.ack_deliveries(db, body)


@router_v1.get(
    "/agent/files/{file_id}",
    summary="Скачать файл уведомления",
    description="Бинарный ответ для агента. Нужен X-Agent-Token при включённой проверке.",
    dependencies=[Depends(require_agent_token)],
    responses={200: {"content": {"application/octet-stream": {}}}},
)
async def agent_file(file_id: UUID, db: DbSession) -> Response:
    content, media_type = await svc.get_file_content(db, file_id)
    return build_binary_response(content, media_type=media_type)
