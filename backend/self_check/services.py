from __future__ import annotations
import re
from self_check._common import PatternSpec, scan_layer_patterns
from self_check.services_update_flush import collect_errors as collect_update_flush_errors

_PATTERNS: tuple[PatternSpec, ...] = (
    (re.compile(r"^\s*(?:from\s+api\b|import\s+api\b)", re.MULTILINE), "services не импортирует api"),
    (re.compile(r"^\s*(?:from\s+fastapi\b|import\s+fastapi\b)", re.MULTILINE), "services не импортирует fastapi"),
    (re.compile(r"\bdb\.commit\s*\("), "commit в service запрещён — только flush"),
)


def collect_errors() -> list[str]:
    """Собрать нарушения self-check для services."""
    errors = scan_layer_patterns("services", _PATTERNS, tag="services")
    errors.extend(collect_update_flush_errors())
    return errors
