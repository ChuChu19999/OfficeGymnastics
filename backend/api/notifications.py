from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import HTMLResponse, Response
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

health_router = APIRouter(tags=["health"])
kinds_router = APIRouter(tags=["kinds"])
payloads_router = APIRouter(tags=["payloads"])
preview_router = APIRouter(tags=["preview"])
schedules_router = APIRouter(tags=["schedules"])
exclusions_router = APIRouter(tags=["exclusions"])
broadcasts_router = APIRouter(tags=["broadcasts"])
agents_router = APIRouter(tags=["agents"])


@health_router.get(
    "/health",
    response_model=HealthResponse,
    summary="Проверка работоспособности",
    description="Проверяет доступность PostgreSQL (SELECT 1) и возвращает статус и задержку.",
)
async def health(db: DbSession) -> HealthResponse:
    return await health_svc.get_application_health(db)


@kinds_router.get(
    "/kinds",
    response_model=list[KindResponse],
    summary="Список видов уведомлений",
    description="Вернуть все неудалённые виды уведомлений.",
)
async def list_kinds(db: DbSession):
    return await svc.list_kinds(db)


@kinds_router.post(
    "/kinds",
    response_model=KindResponse,
    summary="Создать вид уведомления",
    description=(
        "Завести новый тип уведомлений. "
        "code — короткое имя латиницей (office_gymnastics, rocket_alert), его потом указывают в программе на ПК "
        "и в срочной рассылке. name — название по-русски для людей."
    ),
)
async def create_kind(body: KindCreate, db: DbSession):
    return await svc.create_kind(db, body)


@kinds_router.patch(
    "/kinds/{kind_id}",
    response_model=KindResponse,
    summary="Обновить вид уведомления",
    description="Поменять название, пояснение или включить/выключить вид.",
)
async def update_kind(kind_id: UUID, body: KindUpdate, db: DbSession):
    return await svc.update_kind(db, kind_id, body)


@payloads_router.get(
    "/payloads",
    response_model=list[PayloadResponse],
    summary="Список текстов уведомлений",
    description="Тексты, которые показываются сотрудникам. Можно отфильтровать по виду.",
)
async def list_payloads(
    db: DbSession,
    kind_id: Annotated[
        UUID | None,
        Query(description="Показать только тексты этого вида. Не указывайте — будут все."),
    ] = None,
) -> list[PayloadResponse]:
    return await svc.list_payloads(db, kind_id=kind_id)


@payloads_router.post(
    "/payloads",
    response_model=PayloadResponse,
    summary="Создать текст уведомления",
    description="Заголовок и текст для вида. Картинку можно добавить отдельным запросом ниже.",
)
async def create_payload(body: PayloadCreate, db: DbSession) -> PayloadResponse:
    return await svc.create_payload(db, body)


@payloads_router.post(
    "/payloads/{payload_id}/image",
    response_model=PayloadResponse,
    summary="Прикрепить картинку к тексту",
    description="Загрузите файл PNG, JPEG или WebP. Сначала создайте текст уведомления.",
)
async def upload_payload_image(
    payload_id: UUID,
    db: DbSession,
    file: Annotated[UploadFile, File(description="Картинка PNG, JPEG или WebP")],
) -> PayloadResponse:
    content = await file.read()
    return await svc.set_payload_image(
        db,
        payload_id,
        content=content,
        content_type=file.content_type or "application/octet-stream",
        original_name=file.filename,
    )


@preview_router.get(
    "/payloads/{payload_id}/preview",
    response_class=HTMLResponse,
    summary="Превью уведомления",
    description=(
        "Показывает макет всплывающего окна: заголовок, текст и картинку. "
        "В Swagger: укажите id текста → Try it out → Execute. "
        "Чтобы увидеть нормальную страницу, откройте Request URL ответа в новой вкладке браузера "
        "(или перейдите по preview_url из ответа GET/POST payloads)."
    ),
    responses={200: {"content": {"text/html": {}}}},
)
async def preview_payload(payload_id: UUID, db: DbSession) -> HTMLResponse:
    html = await svc.build_payload_preview_page(db, payload_id)
    return HTMLResponse(content=html)


@payloads_router.get(
    "/payloads/{payload_id}/image",
    summary="Картинка текста уведомления",
    description="Картинка для превью (подгружается страницей превью).",
    responses={200: {"content": {"image/*": {}, "application/octet-stream": {}}}},
)
async def payload_image(payload_id: UUID, db: DbSession) -> Response:
    content, media_type = await svc.get_payload_image_content(db, payload_id)
    return build_binary_response(content, media_type=media_type)


@schedules_router.get(
    "/schedules",
    response_model=list[ScheduleResponse],
    summary="Список расписаний",
    description="Когда и как часто показывать уведомления по видам.",
)
async def list_schedules(
    db: DbSession,
    kind_id: Annotated[
        UUID | None,
        Query(description="Фильтр по UUID вида."),
    ] = None,
):
    return await svc.list_schedules(db, kind_id=kind_id)


@schedules_router.post(
    "/schedules",
    response_model=ScheduleResponse,
    summary="Создать расписание",
    description="Задать, в какие часы или с каким интервалом показывать уведомления выбранного вида.",
)
async def create_schedule(body: ScheduleCreate, db: DbSession):
    return await svc.create_schedule(db, body)


@exclusions_router.get(
    "/exclusions",
    response_model=list[ExclusionResponse],
    summary="Список исключений",
    description="Кому и когда уведомления не отправлять.",
)
async def list_exclusions(db: DbSession):
    return await svc.list_exclusions(db)


@exclusions_router.post(
    "/exclusions",
    response_model=ExclusionResponse,
    summary="Создать исключение",
    description=(
        "Не слать уведомления выбранным людям, компьютерам или в указанные даты. "
        "Пустое поле значит «любой» (любой человек, любой ПК, без границы даты)."
    ),
)
async def create_exclusion(body: ExclusionCreate, db: DbSession):
    return await svc.create_exclusion(db, body)


@broadcasts_router.post(
    "/broadcasts",
    response_model=BroadcastResponse,
    summary="Срочная рассылка всем",
    description=(
        "Отправить уведомление сразу на все рабочие места "
        "(например ракетная опасность). Учитываются исключения и список видов у программы на ПК."
    ),
)
async def create_broadcast(body: BroadcastCreate, db: DbSession) -> BroadcastResponse:
    return await svc.create_broadcast(db, body)


@agents_router.post(
    "/agents/register",
    response_model=AgentRegisterResponse,
    summary="Зарегистрировать программу на ПК",
    description=(
        "Программа на компьютере сообщает, куда слать уведомления. "
        "В ответе могут быть пропущенные сообщения, пока ПК был выключен."
    ),
    dependencies=[Depends(require_agent_token)],
)
async def agents_register(body: AgentRegisterRequest, db: DbSession) -> AgentRegisterResponse:
    return await svc.register_agent(db, body)


@agents_router.post(
    "/agents/unregister",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Снять программу с учёта",
    description="Вызвать, когда программа на ПК завершает работу.",
    dependencies=[Depends(require_agent_token)],
)
async def agents_unregister(body: AgentUnregisterRequest, db: DbSession) -> None:
    await svc.unregister_agent(db, body)


@agents_router.post(
    "/agents/ack",
    response_model=AgentAckResponse,
    summary="Подтвердить показ",
    description="Программа на ПК сообщает, какие из пропущенных уведомлений уже показали сотруднику.",
    dependencies=[Depends(require_agent_token)],
)
async def agents_ack(body: AgentAckRequest, db: DbSession) -> AgentAckResponse:
    return await svc.ack_deliveries(db, body)


@agents_router.get(
    "/agent/files/{file_id}",
    summary="Скачать файл уведомления",
    description="Бинарный ответ для агента. Нужен X-Agent-Token при включённой проверке.",
    dependencies=[Depends(require_agent_token)],
    responses={200: {"content": {"application/octet-stream": {}}}},
)
async def agent_file(file_id: UUID, db: DbSession) -> Response:
    content, media_type = await svc.get_file_content(db, file_id)
    return build_binary_response(content, media_type=media_type)


router_v1.include_router(health_router)
router_v1.include_router(kinds_router)
router_v1.include_router(payloads_router)
router_v1.include_router(preview_router)
router_v1.include_router(schedules_router)
router_v1.include_router(exclusions_router)
router_v1.include_router(broadcasts_router)
router_v1.include_router(agents_router)
