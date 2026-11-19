from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from fastapi.responses import HTMLResponse, Response
from core.auth_decorators import IsAuthenticated
from core.deps import DbSession, require_agent_token
from core.responses import build_binary_response
from core.security import verify_token_or_login_redirect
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
    ExclusionUpdate,
    HealthResponse,
    KindCreate,
    KindResponse,
    KindUpdate,
    PayloadCreate,
    PayloadResponse,
    PayloadUpdate,
    RegistrationListResponse,
    RegistrationResponse,
    RegistrationUpdate,
    ScheduleCreate,
    ScheduleResponse,
    ScheduleUpdate,
)
from services import health as health_svc, notifications as svc, registrations as registrations_svc

router_v1 = APIRouter(prefix="/v1")

health_router = APIRouter(tags=["health"])
kinds_router = APIRouter(tags=["kinds"])
payloads_router = APIRouter(tags=["payloads"])
preview_router = APIRouter(tags=["preview"])
schedules_router = APIRouter(tags=["schedules"])
exclusions_router = APIRouter(tags=["exclusions"])
broadcasts_router = APIRouter(tags=["broadcasts"])
agents_router = APIRouter(tags=["agents"])
registrations_router = APIRouter(tags=["registrations"])


@health_router.get(
    "/health",
    response_model=HealthResponse,
    summary="Проверка работоспособности",
    description="Проверяет доступность PostgreSQL (SELECT 1) и возвращает статус и задержку.",
)
# @IsAuthenticated
async def health(db: DbSession) -> HealthResponse:
    return await health_svc.get_application_health(db)


@kinds_router.get(
    "/kinds",
    response_model=list[KindResponse],
    summary="Список видов уведомлений",
    description="Вернуть все неудалённые виды уведомлений.",
)
@IsAuthenticated
async def list_kinds(db: DbSession):
    return await svc.list_kinds(db)


@kinds_router.post(
    "/kinds",
    response_model=KindResponse,
    summary="Добавить вид уведомления",
    description=(
        "Добавить вид уведомления. "
        "code — код латиницей (office_gymnastics, rocket_alert), его потом указывают в программе на ПК "
        "и в срочной рассылке. name — название по-русски."
    ),
)
@IsAuthenticated
async def create_kind(body: KindCreate, db: DbSession):
    return await svc.create_kind(db, body)


@kinds_router.patch(
    "/kinds/{kind_id}",
    response_model=KindResponse,
    summary="Обновить вид уведомления",
    description="Поменять название, описание или активность вида.",
)
@IsAuthenticated
async def update_kind(kind_id: UUID, body: KindUpdate, db: DbSession):
    return await svc.update_kind(db, kind_id, body)


@kinds_router.delete(
    "/kinds/{kind_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить вид уведомления",
    description="Физически удаляет вид. Связанные уведомления, расписания и исключения удаляются каскадно.",
)
@IsAuthenticated
async def delete_kind(kind_id: UUID, db: DbSession) -> None:
    await svc.delete_kind(db, kind_id)


@payloads_router.get(
    "/payloads",
    response_model=list[PayloadResponse],
    summary="Список уведомлений",
    description="Уведомления, которые показываются сотрудникам. Можно отфильтровать по виду.",
)
@IsAuthenticated
async def list_payloads(
    db: DbSession,
    kind_id: Annotated[
        UUID | None,
        Query(description="Показать только уведомления этого вида. Не указывайте — будут все."),
    ] = None,
) -> list[PayloadResponse]:
    return await svc.list_payloads(db, kind_id=kind_id)


@payloads_router.post(
    "/payloads",
    response_model=PayloadResponse,
    summary="Добавить уведомление",
    description="Заголовок и текст уведомления для вида. Вложение (изображение или HTML) — отдельным запросом ниже.",
)
@IsAuthenticated
async def create_payload(body: PayloadCreate, db: DbSession) -> PayloadResponse:
    return await svc.create_payload(db, body)


@payloads_router.post(
    "/payloads/{payload_id}/image",
    response_model=PayloadResponse,
    summary="Прикрепить вложение к уведомлению",
    description=(
        "Загрузите PNG, JPEG, WebP или HTML (со встроенными CSS и script). "
        "Файл откроется по кнопке «Подробности» в агенте. Сначала создайте уведомление."
    ),
)
@IsAuthenticated
async def upload_payload_image(
    payload_id: UUID,
    db: DbSession,
    file: Annotated[UploadFile, File(description="PNG, JPEG, WebP или HTML")],
) -> PayloadResponse:
    content = await file.read()
    return await svc.set_payload_image(
        db,
        payload_id,
        content=content,
        content_type=file.content_type or "application/octet-stream",
        original_name=file.filename,
    )


@payloads_router.delete(
    "/payloads/{payload_id}/image",
    response_model=PayloadResponse,
    summary="Открепить вложение от уведомления",
    description="Удаляет привязанный файл (изображение или HTML). Само уведомление остаётся.",
)
@IsAuthenticated
async def delete_payload_image(payload_id: UUID, db: DbSession) -> PayloadResponse:
    return await svc.clear_payload_image(db, payload_id)


@payloads_router.patch(
    "/payloads/{payload_id}",
    response_model=PayloadResponse,
    summary="Обновить уведомление",
    description="Поменять заголовок, текст уведомления или активность.",
)
@IsAuthenticated
async def update_payload(payload_id: UUID, body: PayloadUpdate, db: DbSession) -> PayloadResponse:
    return await svc.update_payload(db, payload_id, body)


@payloads_router.delete(
    "/payloads/{payload_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить уведомление",
    description="Физически удаляет уведомление и связанное вложение, если оно было.",
)
@IsAuthenticated
async def delete_payload(payload_id: UUID, db: DbSession) -> None:
    await svc.delete_payload(db, payload_id)


@preview_router.get(
    "/payloads/{payload_id}/preview",
    response_class=HTMLResponse,
    summary="Предпросмотр уведомления",
    description=(
        "Макет окна агента (заголовок, текст, «Подробности») и блок вложения "
        "(картинка или HTML со script/CSS). "
        "Откройте Request URL / preview_url в новой вкладке браузера."
    ),
    responses={200: {"content": {"text/html": {}}}},
    dependencies=[Depends(verify_token_or_login_redirect)],
)
async def preview_payload(payload_id: UUID, request: Request, db: DbSession) -> HTMLResponse:
    access_token = request.query_params.get("access_token")
    html = await svc.build_payload_preview_page(db, payload_id, access_token=access_token)
    return HTMLResponse(content=html)


@payloads_router.get(
    "/payloads/{payload_id}/image",
    summary="Вложение уведомления",
    description=(
        "Файл для «Подробности» в агенте и предпросмотра: изображение или HTML "
        "(text/html, script и CSS внутри страницы работают). "
        "Отдаётся inline, без attachment. Без BFF-сессии — редирект на OIDC login."
    ),
    responses={
        200: {
            "content": {
                "image/*": {},
                "text/html": {},
                "application/octet-stream": {},
            }
        },
        302: {"description": "Редирект на /api/v1/auth/login"},
    },
    dependencies=[Depends(verify_token_or_login_redirect)],
)
async def payload_image(payload_id: UUID, db: DbSession) -> Response:
    content, media_type = await svc.get_payload_image_content(db, payload_id)
    return build_binary_response(content, media_type=media_type)


@schedules_router.get(
    "/schedules",
    response_model=list[ScheduleResponse],
    summary="Список расписаний",
    description="Когда и как часто показывать конкретные уведомления.",
)
@IsAuthenticated
async def list_schedules(
    db: DbSession,
    kind_id: Annotated[
        UUID | None,
        Query(description="Фильтр по UUID вида (через уведомление)."),
    ] = None,
    payload_id: Annotated[
        UUID | None,
        Query(description="Фильтр по UUID уведомления."),
    ] = None,
):
    return await svc.list_schedules(db, kind_id=kind_id, payload_id=payload_id)


@schedules_router.post(
    "/schedules",
    response_model=ScheduleResponse,
    summary="Добавить расписание",
    description="Задать, в какие часы или с каким интервалом показывать выбранное уведомление.",
)
@IsAuthenticated
async def create_schedule(body: ScheduleCreate, db: DbSession):
    return await svc.create_schedule(db, body)


@schedules_router.patch(
    "/schedules/{schedule_id}",
    response_model=ScheduleResponse,
    summary="Обновить расписание",
    description="Поменять режим, времена или интервал расписания.",
)
@IsAuthenticated
async def update_schedule(schedule_id: UUID, body: ScheduleUpdate, db: DbSession):
    return await svc.update_schedule(db, schedule_id, body)


@schedules_router.delete(
    "/schedules/{schedule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить расписание",
    description="Физически удаляет расписание.",
)
@IsAuthenticated
async def delete_schedule(schedule_id: UUID, db: DbSession) -> None:
    await svc.delete_schedule(db, schedule_id)


@exclusions_router.get(
    "/exclusions",
    response_model=list[ExclusionResponse],
    summary="Список исключений",
    description="Кому уведомления не отправлять.",
)
@IsAuthenticated
async def list_exclusions(db: DbSession):
    return await svc.list_exclusions(db)


@exclusions_router.post(
    "/exclusions",
    response_model=ExclusionResponse,
    summary="Добавить исключение",
    description=(
        "Не слать уведомления выбранным людям или компьютерам. Пустое поле значит «любой» (любой человек, любой ПК)."
    ),
)
@IsAuthenticated
async def create_exclusion(body: ExclusionCreate, db: DbSession):
    return await svc.create_exclusion(db, body)


@exclusions_router.patch(
    "/exclusions/{exclusion_id}",
    response_model=ExclusionResponse,
    summary="Обновить исключение",
    description="Поменять условия исключения или активность.",
)
@IsAuthenticated
async def update_exclusion(exclusion_id: UUID, body: ExclusionUpdate, db: DbSession):
    return await svc.update_exclusion(db, exclusion_id, body)


@exclusions_router.delete(
    "/exclusions/{exclusion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить исключение",
    description="Физически удаляет исключение.",
)
@IsAuthenticated
async def delete_exclusion(exclusion_id: UUID, db: DbSession) -> None:
    await svc.delete_exclusion(db, exclusion_id)


@broadcasts_router.post(
    "/broadcasts",
    response_model=BroadcastResponse,
    summary="Срочная рассылка всем",
    description=(
        "Отправить уведомление сразу на все рабочие места "
        "(например ракетная опасность). Учитываются исключения и список видов у программы на ПК."
    ),
)
@IsAuthenticated
async def create_broadcast(body: BroadcastCreate, db: DbSession) -> BroadcastResponse:
    return await svc.create_broadcast(db, body)


@agents_router.post(
    "/agents/register",
    response_model=AgentRegisterResponse,
    summary="Зарегистрировать программу на ПК",
    description=(
        "Программа на компьютере сообщает, куда слать уведомления. "
        "В ответе могут быть пропущенные уведомления, пока ПК был выключен."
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


@registrations_router.get(
    "/registrations",
    response_model=RegistrationListResponse,
    summary="Список регистраций агентов",
    description=(
        "Зарегистрированные пользователи/ПК с ФИО и подразделением из HR. Фильтры и сортировка; пагинация серверная."
    ),
)
@IsAuthenticated
async def list_registrations(
    db: DbSession,
    page: Annotated[int, Query(ge=1, description="Номер страницы")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 20,
    username: Annotated[str | None, Query(description="Поиск по логину")] = None,
    hostname: Annotated[str | None, Query(description="Поиск по имени ПК")] = None,
    callback_base_url: Annotated[str | None, Query(description="Поиск по callback URL")] = None,
    is_active: Annotated[bool | None, Query(description="Только активные / только неактивные")] = None,
    employee_full_name: Annotated[str | None, Query(description="Поиск по ФИО")] = None,
    employee_department: Annotated[str | None, Query(description="Поиск по подразделению")] = None,
    employee_division: Annotated[str | None, Query(description="Поиск по отделу")] = None,
    sort_by: Annotated[
        str,
        Query(
            description=(
                "Поле сортировки: employee_full_name, username, employee_department, "
                "employee_division, hostname, callback_base_url, created_at, is_active. "
                "Иное / пустое — last_seen_at (дефолт списка)."
            )
        ),
    ] = "last_seen_at",
    sort_order: Annotated[str, Query(description="asc или desc")] = "desc",
) -> RegistrationListResponse:
    return await registrations_svc.list_registrations(
        db,
        page=page,
        page_size=page_size,
        username=username,
        hostname=hostname,
        callback_base_url=callback_base_url,
        is_active=is_active,
        employee_full_name=employee_full_name,
        employee_department=employee_department,
        employee_division=employee_division,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@registrations_router.get(
    "/registrations/search",
    response_model=list[RegistrationResponse],
    summary="Поиск регистраций по ФИО",
    description="Пикер исключений. Минимум 3 символа. Все совпадения без пагинации.",
)
@IsAuthenticated
async def search_registrations(
    db: DbSession,
    search_fio: Annotated[str, Query(min_length=3, description="Часть ФИО")],
) -> list[RegistrationResponse]:
    return await registrations_svc.search_registrations(db, search_fio=search_fio)


@registrations_router.patch(
    "/registrations/{registration_id}",
    response_model=RegistrationResponse,
    summary="Изменить активность регистрации",
    description=(
        "Единственное редактируемое поле: is_active. False — ручная блокировка (не снимается при register агента)."
    ),
)
@IsAuthenticated
async def update_registration(
    registration_id: UUID,
    body: RegistrationUpdate,
    db: DbSession,
) -> RegistrationResponse:
    return await registrations_svc.update_registration(db, registration_id, body)


router_v1.include_router(health_router)
router_v1.include_router(kinds_router)
router_v1.include_router(payloads_router)
router_v1.include_router(preview_router)
router_v1.include_router(schedules_router)
router_v1.include_router(exclusions_router)
router_v1.include_router(broadcasts_router)
router_v1.include_router(agents_router)
router_v1.include_router(registrations_router)
