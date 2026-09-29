from __future__ import annotations
from urllib.parse import quote
from fastapi.responses import ORJSONResponse, Response

__all__ = ["ORJSONResponse", "build_binary_response"]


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
