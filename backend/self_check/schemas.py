from __future__ import annotations
import re
from self_check._common import PatternSpec, scan_layer_patterns
from self_check.schemas_nullable import collect_errors as collect_nullable_errors

_PATTERNS: tuple[PatternSpec, ...] = (
    (
        re.compile(
            r"^\s*(?:from\s+(?:services|repositories|api)\b|import\s+(?:services|repositories|api)\b)", re.MULTILINE
        ),
        "schemas не импортирует services/repositories/api",
    ),
    (re.compile(r"\bclass\s+Config\b"), "Pydantic V1 class Config запрещён — ConfigDict"),
    (re.compile(r"@validator\b"), "Pydantic V1 @validator запрещён"),
    (re.compile(r"orm_mode\s*="), "orm_mode запрещён — from_attributes"),
)


def collect_errors() -> list[str]:
    """Собрать нарушения self-check для schemas."""
    errors = scan_layer_patterns("schemas", _PATTERNS, tag="schemas")
    errors.extend(collect_nullable_errors())
    return errors
