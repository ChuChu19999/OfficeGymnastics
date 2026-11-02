from __future__ import annotations
from typing import Any
from urllib.parse import quote
import orjson
from starlette.responses import JSONResponse, Response

__all__ = ["OrjsonJSONResponse", "build_binary_response"]


class OrjsonJSONResponse(JSONResponse):
    """JSON через orjson для exception handlers (без response_model)."""

    media_type = "application/json"

    def render(self, content: Any) -> bytes:
        return orjson.dumps(content, option=orjson.OPT_NON_STR_KEYS)


def build_binary_response(
    content: bytes,
    *,
    media_type: str,
    filename: str | None = None,
) -> Response:
    """Собрать HTTP-ответ с бинарным телом для скачивания или отдачи файла."""
    headers: dict[str, str] = {}
    if filename:
        encoded = quote(filename)
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded}"
    return Response(content=content, media_type=media_type, headers=headers)
