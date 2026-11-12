from __future__ import annotations
from typing import Annotated
from fastapi import APIRouter, Query
from core.auth_decorators import IsAuthenticated
from schemas.employee import EmployeePickerItem
from services import hr_employees as hr_svc

router = APIRouter(tags=["employees"])


@router.get(
    "/employees/search",
    response_model=list[EmployeePickerItem],
    summary="Поиск сотрудников по ФИО",
    description="Пикер для исключений. Минимум 3 символа. Данные из HR API.",
)
@IsAuthenticated
async def search_employees(
    search_fio: Annotated[str, Query(min_length=3, description="Часть ФИО")],
) -> list[EmployeePickerItem]:
    return await hr_svc.search_employees_by_fio(search_fio)
