from __future__ import annotations
from pydantic import BaseModel, Field


class EmployeePickerItem(BaseModel):
    full_name: str = Field(description="ФИО сотрудника.")
    ad_login: str | None = Field(default=None, description="Логин из HR (как вернул API).")
    job_title: str | None = Field(default=None, description="Должность.")
    work_place: str | None = Field(default=None, description="Подразделение / место работы.")
    hash_md5: str | None = Field(default=None, description="hashMd5 сотрудника в HR.")
