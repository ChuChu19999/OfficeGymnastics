from __future__ import annotations
from typing import Any, Literal, NoReturn
from urllib.parse import quote
import httpx
from core.config import settings
from core.exceptions import ServiceUnavailableError
from core.http_clients import get_hr_client
from core.logger import logger

_JSON_HEADERS = {"Content-Type": "application/json"}
_HR_UNAVAILABLE = "HR API недоступен"

HrMethod = Literal["GET", "POST"]


def _hr_url(path: str) -> str:
    """Собрать полный URL HR API из базового адреса и пути."""
    base = settings.HR_API_URL.rstrip("/")
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{base}{path}"


def _raise_unavailable(
    exc: Exception,
    *,
    method: HrMethod | None = None,
    path: str | None = None,
) -> NoReturn:
    """Залогировать сбой HR API и выбросить ServiceUnavailableError."""
    if method is not None and path is not None:
        logger.error("{} {} {}: {}", _HR_UNAVAILABLE, method, _hr_url(path), exc)
    else:
        logger.error("{}: {}", _HR_UNAVAILABLE, exc)
    raise ServiceUnavailableError(f"{_HR_UNAVAILABLE}: {exc}") from exc


async def hr_request_json(
    method: HrMethod,
    path: str,
    *,
    params: dict[str, str | int | bool] | None = None,
    json_body: dict[str, Any] | None = None,
) -> tuple[int, Any]:
    """Выполнить запрос к HR API и вернуть (status_code, json_body)."""
    client = get_hr_client()
    url = _hr_url(path)
    headers = _JSON_HEADERS if json_body is not None else None
    try:
        response = await client.request(
            method,
            url,
            headers=headers,
            params=params,
            json=json_body,
        )
    except httpx.RequestError as exc:
        _raise_unavailable(exc, method=method, path=path)

    try:
        if not response.content:
            return response.status_code, None
        return response.status_code, response.json()
    except ValueError as exc:
        _raise_unavailable(exc, method=method, path=path)


async def hr_get_employees_by_fio(
    search_fio: str,
    *,
    include_dismissed: bool = True,
    include_photo: bool = False,
    records_number: int = 10,
) -> tuple[int, Any]:
    """Запросить сотрудников по части ФИО."""
    return await hr_request_json(
        "GET",
        f"/api/v2/employee/by-fio/{quote(search_fio, safe='')}",
        params={
            "includeDismissed": "true" if include_dismissed else "false",
            "includePhoto": "true" if include_photo else "false",
            "recordsNumber": records_number,
        },
    )


async def hr_post_employees_by_logins(
    logins: list[str],
    *,
    include_dismissed: bool,
    include_extended: bool = False,
    include_photo: bool = False,
    include_exp: bool = False,
    include_appointments: bool = False,
    include_photo_urls: bool = False,
) -> tuple[int, Any]:
    """Запросить сотрудников пакетом по AD-логинам (без @домена)."""
    return await hr_request_json(
        "POST",
        "/api/v2/employee/by-logins",
        json_body={
            "includeExtended": include_extended,
            "includePhoto": include_photo,
            "includeExp": include_exp,
            "includeDismissed": include_dismissed,
            "includeAppointments": include_appointments,
            "includePhotoUrls": include_photo_urls,
            "logins": logins,
        },
    )
