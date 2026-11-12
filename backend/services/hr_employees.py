from __future__ import annotations
import asyncio
from dataclasses import dataclass
from typing import Any, Literal
import orjson
from core.config import settings
from core.exceptions import ServiceUnavailableError
from core.hr_client import hr_get_employees_by_fio, hr_post_employees_by_logins
from core.logger import logger
from schemas.employee import EmployeePickerItem

EmploymentLabel = Literal["working", "dismissed", "unknown"]

UNKNOWN_FULL_NAME = "Неизвестный пользователь"
DISMISSED_FULL_NAME = "Уволенный пользователь"


@dataclass(frozen=True, slots=True)
class EmployeeDirectoryInfo:
    """Данные сотрудника из HR для строки регистрации агента."""

    full_name: str
    department: str | None
    division: str | None
    status: EmploymentLabel


def normalize_ad_login(raw: str) -> str:
    """Вернуть логин без домена: user@corp → user (нижний регистр)."""
    value = raw.strip()
    if "@" in value:
        value = value.split("@", 1)[0]
    return value.lower()


def _employee_login_key(employee: dict[str, Any]) -> str | None:
    raw = employee.get("adLogin") or employee.get("login")
    if not isinstance(raw, str) or not raw.strip():
        return None
    return normalize_ad_login(raw)


def _extract_department_division(employee: dict[str, Any]) -> tuple[str | None, str | None]:
    raw_department = employee.get("workPlace")
    department = raw_department.strip() or None if isinstance(raw_department, str) else None

    division: str | None = None
    work_place_json = employee.get("workPlaceJson")
    if isinstance(work_place_json, str):
        try:
            work_place_json = orjson.loads(work_place_json)
        except (ValueError, TypeError):
            work_place_json = None
    if isinstance(work_place_json, list) and work_place_json:
        last = work_place_json[-1]
        if isinstance(last, str) and last.strip():
            division = last.strip()

    return department, division


def _normalize_employees_response(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        items = payload.get("items") or payload.get("data") or payload.get("employees")
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]
        return [payload]
    return []


def _employees_by_login(payload: Any) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for employee in _normalize_employees_response(payload):
        key = _employee_login_key(employee)
        if key is None:
            continue
        result[key] = employee
    return result


async def _fetch_by_logins(logins: list[str], *, include_dismissed: bool) -> dict[str, dict[str, Any]]:
    if not logins:
        return {}
    status_code, body = await hr_post_employees_by_logins(logins, include_dismissed=include_dismissed)
    if status_code == 404:
        return {}
    if status_code >= 400:
        logger.warning("HR by-logins HTTP {}: includeDismissed={}", status_code, include_dismissed)
        return {}
    return _employees_by_login(body)


def resolve_employee_directory(
    *,
    working: dict[str, Any] | None,
    dismissed: dict[str, Any] | None,
) -> EmployeeDirectoryInfo:
    """Собрать ФИО/подразделение/отдел по паре ответов includeDismissed false/true."""
    if working is not None:
        full_name = (working.get("fullName") or "").strip() or UNKNOWN_FULL_NAME
        department, division = _extract_department_division(working)
        return EmployeeDirectoryInfo(
            full_name=full_name,
            department=department,
            division=division,
            status="working",
        )
    if dismissed is not None:
        department, division = _extract_department_division(dismissed)
        return EmployeeDirectoryInfo(
            full_name=DISMISSED_FULL_NAME,
            department=department,
            division=division,
            status="dismissed",
        )
    return EmployeeDirectoryInfo(
        full_name=UNKNOWN_FULL_NAME,
        department=None,
        division=None,
        status="unknown",
    )


async def get_employees_directory_by_logins(raw_logins: list[str]) -> dict[str, EmployeeDirectoryInfo]:
    """
    Вернуть справочник по нормализованному логину.
    Два запроса: includeDismissed false и true. Ошибка HR — пустой справочник (деградация списка).
    """
    unique_logins = sorted({normalize_ad_login(login) for login in raw_logins if login and login.strip()})
    if not unique_logins:
        return {}
    if not settings.HR_API_URL.strip():
        return {
            login: EmployeeDirectoryInfo(
                full_name=UNKNOWN_FULL_NAME,
                department=None,
                division=None,
                status="unknown",
            )
            for login in unique_logins
        }

    try:
        working_map, dismissed_map = await asyncio.gather(
            _fetch_by_logins(unique_logins, include_dismissed=False),
            _fetch_by_logins(unique_logins, include_dismissed=True),
        )
    except ServiceUnavailableError as exc:
        logger.warning("HR API недоступен при обогащении регистраций: {}", exc)
        working_map, dismissed_map = {}, {}

    return {
        login: resolve_employee_directory(
            working=working_map.get(login),
            dismissed=dismissed_map.get(login),
        )
        for login in unique_logins
    }


def _to_picker_item(employee: dict[str, Any]) -> EmployeePickerItem | None:
    full_name = (employee.get("fullName") or "").strip()
    if not full_name:
        return None
    ad_login_raw = employee.get("adLogin") or employee.get("login")
    ad_login = ad_login_raw.strip() if isinstance(ad_login_raw, str) and ad_login_raw.strip() else None
    job_title_raw = employee.get("jobTitle") or employee.get("position")
    job_title = job_title_raw.strip() if isinstance(job_title_raw, str) and job_title_raw.strip() else None
    work_place_raw = employee.get("workPlace")
    work_place = work_place_raw.strip() if isinstance(work_place_raw, str) and work_place_raw.strip() else None
    hash_raw = employee.get("hashMd5")
    hash_md5 = hash_raw.strip() if isinstance(hash_raw, str) and hash_raw.strip() else None
    return EmployeePickerItem(
        full_name=full_name,
        ad_login=ad_login,
        job_title=job_title,
        work_place=work_place,
        hash_md5=hash_md5,
    )


async def search_employees_by_fio(search_fio: str) -> list[EmployeePickerItem]:
    """Искать сотрудников по ФИО (от 3 символов) для пикера исключений."""
    query = search_fio.strip()
    if len(query) < 3:
        return []
    if not settings.HR_API_URL.strip():
        return []

    status_code, payload = await hr_get_employees_by_fio(
        query,
        include_dismissed=True,
        include_photo=False,
        records_number=10,
    )

    if status_code == 404:
        return []
    if status_code >= 400:
        raise ServiceUnavailableError(f"HR API недоступен: HTTP {status_code}")

    items: list[EmployeePickerItem] = []
    seen: set[str] = set()
    for employee in _normalize_employees_response(payload):
        item = _to_picker_item(employee)
        if item is None:
            continue
        key = item.hash_md5 or f"{item.full_name}:{item.ad_login or ''}"
        if key in seen:
            continue
        seen.add(key)
        items.append(item)
    return items
