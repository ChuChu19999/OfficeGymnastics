from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from core.logger import logger
from core.path_prefix import PUBLIC_PATH_PREFIX
from core.responses import OrjsonJSONResponse

try:
    import swagger_ui_bundle  # pyright: ignore[reportMissingImports]

    SWAGGER_UI_AVAILABLE = True
except ImportError:
    SWAGGER_UI_AVAILABLE = False
    swagger_ui_bundle = None


def _public_prefix(request: Request) -> str:
    """Префикс за прокси (/officegym) для ссылок Swagger после strip на HAProxy."""
    forwarded = (request.headers.get("x-forwarded-prefix") or "").rstrip("/")
    root = str(request.scope.get("root_path") or "").rstrip("/")
    # StripPublicPathPrefixMiddleware снимает /officegym и часто не оставляет root_path;
    # HAProxy тоже не всегда шлёт x-forwarded-prefix — без fallback JS/CSS идут на /static → 404.
    return forwarded or root or PUBLIC_PATH_PREFIX.rstrip("/")


def get_swagger_ui_html_local(
    *,
    openapi_url: str,
    title: str,
    prefix: str = "",
) -> HTMLResponse:
    """Вернуть HTML Swagger UI с локальными файлами."""
    base = prefix.rstrip("/")
    swagger_js_url = f"{base}/static/swagger-ui/swagger-ui-bundle.js"
    swagger_css_url = f"{base}/static/swagger-ui/swagger-ui.css"

    return get_swagger_ui_html(
        openapi_url=openapi_url,
        title=title,
        swagger_js_url=swagger_js_url,
        swagger_css_url=swagger_css_url,
        swagger_favicon_url="",
    )


async def custom_swagger_ui_html(request: Request) -> Response:
    """Отдать локальный Swagger UI (без доступа в интернет)."""
    if not SWAGGER_UI_AVAILABLE:
        return OrjsonJSONResponse(
            status_code=503,
            content={"detail": "Swagger UI недоступен: swagger-ui-bundle не установлен"},
        )

    app = request.app
    prefix = _public_prefix(request)
    openapi_path = app.openapi_url or "/api/openapi.json"
    openapi_url = f"{prefix}{openapi_path}"

    return get_swagger_ui_html_local(
        openapi_url=openapi_url,
        title=app.title + " - Swagger UI",
        prefix=prefix,
    )


def setup_swagger_ui(app: FastAPI) -> None:
    """Смонтировать статику Swagger UI и маршрут /api/docs."""
    if not SWAGGER_UI_AVAILABLE or swagger_ui_bundle is None:
        logger.warning("Swagger UI недоступен: swagger-ui-bundle не установлен")
        return

    try:
        bundle_file = getattr(swagger_ui_bundle, "__file__", None)
        if not bundle_file:
            logger.warning("Swagger UI: у пакета swagger-ui-bundle нет __file__")
            return
        swagger_ui_bundle_path = Path(bundle_file).parent

        static_path = None
        possible_paths = (
            swagger_ui_bundle_path / "vendor",
            swagger_ui_bundle_path / "static",
            swagger_ui_bundle_path,
            swagger_ui_bundle_path / "swagger_ui_bundle" / "static",
        )

        for path in possible_paths:
            if not path.exists():
                continue

            js_file = path / "swagger-ui-bundle.js"
            if js_file.exists():
                static_path = path
                break

            js_file_recursive = next(path.rglob("swagger-ui-bundle.js"), None)
            if js_file_recursive is not None:
                static_path = js_file_recursive.parent
                break

        if static_path and static_path.exists():
            app.mount(
                "/static/swagger-ui",
                StaticFiles(directory=str(static_path)),
                name="swagger-ui",
            )
            logger.info("Swagger UI статика смонтирована из: {}", static_path)
            app.add_api_route(
                "/api/docs",
                custom_swagger_ui_html,
                include_in_schema=False,
                methods=["GET"],
            )
        else:
            logger.warning("Путь к Swagger UI статике не найден. Проверенные пути: {}", possible_paths)
    except OSError as exc:
        logger.warning("Ошибка при монтировании Swagger UI статики: {}", exc, exc_info=True)
