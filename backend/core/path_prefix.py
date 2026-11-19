from __future__ import annotations
from starlette.types import ASGIApp, Receive, Scope, Send

# Публичный префикс на app.gdu.ru. HAProxy сейчас удваивает path —
# снимаем все ведущие /officegym, чтобы совпали /api и /assets.
PUBLIC_PATH_PREFIX = "/officegym"


class StripPublicPathPrefixMiddleware:
    """Снять все ведущие /officegym из path (/officegym/officegym/api → /api)."""

    def __init__(self, app: ASGIApp, prefix: str = PUBLIC_PATH_PREFIX) -> None:
        self.app = app
        self.prefix = prefix.rstrip("/") or PUBLIC_PATH_PREFIX

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            path = scope.get("path") or ""
            prefix = self.prefix
            stripped = ""
            while path == prefix or path.startswith(f"{prefix}/"):
                path = path[len(prefix) :] or "/"
                stripped += prefix
            if stripped:
                # raw_path тоже: иначе StaticFiles/Mount смотрят старый путь → 404 на /assets.
                # root_path нужен для абсолютных ссылок (Swagger UI и т.п.).
                scope = dict(scope)
                scope["path"] = path
                scope["raw_path"] = path.encode("ascii", errors="ignore")
                scope["root_path"] = f"{scope.get('root_path') or ''}{stripped}"
        await self.app(scope, receive, send)
