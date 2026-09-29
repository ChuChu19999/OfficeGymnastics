from __future__ import annotations
from enum import Enum
from typing import TypeVar
from pydantic import AfterValidator

_EnumT = TypeVar("_EnumT", bound=Enum)


def make_enum_validator(enum_cls: type[_EnumT]) -> AfterValidator:
    """Вернуть AfterValidator по значениям enum из models."""
    allowed = {member.value for member in enum_cls}

    def _validate(value: str) -> str:
        if value not in allowed:
            raise ValueError(f"Ожидается одно из: {sorted(allowed)}")
        return value

    return AfterValidator(_validate)
