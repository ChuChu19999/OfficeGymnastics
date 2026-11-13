from __future__ import annotations

_IMAGE_TYPES = frozenset(
    {
        "image/png",
        "image/jpeg",
        "image/webp",
    }
)
_HTML_TYPES = frozenset(
    {
        "text/html",
        "application/xhtml+xml",
    }
)


def is_image_content_type(content_type: str | None) -> bool:
    """Проверить, что MIME относится к допустимому изображению."""
    return _normalize_mime(content_type) in _IMAGE_TYPES


def is_html_content_type(content_type: str | None) -> bool:
    """Проверить, что MIME относится к HTML-вложению."""
    mime = _normalize_mime(content_type)
    return mime in _HTML_TYPES or mime.startswith("text/html")


def normalize_payload_attachment(
    *,
    content: bytes,
    content_type: str | None,
    original_name: str | None = None,
) -> str:
    """Вернуть нормализованный MIME вложения.

    Допустимы PNG/JPEG/WebP и HTML (со встроенными CSS/script).
    При недопустимом типе — ValueError.
    """
    mime = _normalize_mime(content_type)
    if mime == "image/jpg":
        mime = "image/jpeg"
    name = (original_name or "").strip().lower()

    if mime in _IMAGE_TYPES:
        return mime
    if mime in _HTML_TYPES or name.endswith((".html", ".htm")):
        return "text/html; charset=utf-8"
    if _looks_like_html(content):
        return "text/html; charset=utf-8"
    raise ValueError("Допустимы файлы PNG, JPEG, WebP или HTML")


def _normalize_mime(content_type: str | None) -> str:
    raw = (content_type or "").strip().lower()
    if not raw:
        return ""
    return raw.split(";", 1)[0].strip()


def _looks_like_html(content: bytes) -> bool:
    head = content[:512].lstrip().lower()
    return head.startswith(b"<!doctype html") or head.startswith(b"<html")
