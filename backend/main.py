from __future__ import annotations
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Any, cast
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from starlette.middleware.sessions import SessionMiddleware
from api import api_router
from core.config import settings
from core.exception_handlers import business_logic_exception_handler
from core.exceptions import BusinessLogicError
from core.frontend_static import setup_frontend_static
from core.http_clients import close_all_clients, init_hr_client
from core.path_prefix import StripPublicPathPrefixMiddleware
from core.swagger import setup_swagger_ui
from self_check import assert_all_self_checks
from services.schedule_runner import schedule_loop
from utils.app_version import get_app_version

OPENAPI_TAGS = (
    {"name": "health", "description": "Жив ли сервис"},
    {"name": "user", "description": "Текущий пользователь из JWT"},
    {"name": "kinds", "description": "Виды уведомлений (гимнастика, тревога, …)"},
    {"name": "payloads", "description": "Уведомления и изображения, которые видит сотрудник"},
    {"name": "preview", "description": "Посмотреть, как уведомление выглядит на экране"},
    {"name": "schedules", "description": "Во сколько и как часто показывать"},
    {"name": "exclusions", "description": "Кому не слать"},
    {"name": "broadcasts", "description": "Срочная рассылка сразу всем"},
    {"name": "agents", "description": "Программа на рабочих компьютерах"},
    {"name": "registrations", "description": "Зарегистрированные пользователи и ПК"},
    {"name": "employees", "description": "Поиск сотрудников в HR для пикера"},
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Запустить и остановить приложение."""
    assert_all_self_checks()
    init_hr_client()
    stop = asyncio.Event()
    task = asyncio.create_task(schedule_loop(stop))
    try:
        yield
    finally:
        stop.set()
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        await close_all_clients()


app = FastAPI(
    title="Office Notifications API",
    description=(
        "Сервис доставки desktop-уведомлений на рабочие места. "
        "Виды уведомлений универсальны: производственная гимнастика — один из kind."
    ),
    version=get_app_version(),
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url="/api/openapi.json",
    openapi_tags=list(OPENAPI_TAGS),
)


def _fix_file_upload_schemas(node: Any) -> None:
    """Заменить contentMediaType на format=binary — иначе Swagger UI рисует текстовое поле."""
    if isinstance(node, dict):
        if "contentMediaType" in node and node.get("type") in (None, "string"):
            node.pop("contentMediaType", None)
            node["type"] = "string"
            node["format"] = "binary"
        for value in node.values():
            _fix_file_upload_schemas(value)
    elif isinstance(node, list):
        for item in node:
            _fix_file_upload_schemas(item)


def custom_openapi() -> dict[str, Any]:
    """Закэшировать OpenAPI-схему и зафиксировать версию 3.0.2 для локального Swagger UI."""
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
        tags=list(OPENAPI_TAGS),
    )
    openapi_schema["openapi"] = "3.0.2"
    _fix_file_upload_schemas(openapi_schema)
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi

if not settings.SESSION_SECRET.strip():
    raise RuntimeError("SESSION_SECRET обязателен для BFF cookie-сессии")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOWED_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SESSION_SECRET,
    session_cookie=settings.SESSION_COOKIE_NAME,
    max_age=settings.SESSION_MAX_AGE_SECONDS,
    same_site="lax",
    https_only=not settings.DEBUG,
)
# Последний add_middleware выполняется первым.
# Компенсация HAProxy: /officegym(/officegym)/... → /api, /assets, /.
app.add_middleware(StripPublicPathPrefixMiddleware)

app.add_exception_handler(BusinessLogicError, cast(Any, business_logic_exception_handler))
app.include_router(api_router)

setup_swagger_ui(app)
setup_frontend_static(app)
