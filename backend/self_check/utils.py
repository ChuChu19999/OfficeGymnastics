from __future__ import annotations
import re
from self_check._common import PatternSpec, scan_layer_patterns

_PATTERNS: tuple[PatternSpec, ...] = (
    (
        re.compile(
            r"^\s*(?:from\s+(?:services|api|repositories)\b|import\s+(?:services|api|repositories)\b)",
            re.MULTILINE,
        ),
        "utils не импортирует services/api/repositories",
    ),
)


def collect_errors() -> list[str]:
    """Собрать нарушения self-check для utils."""
    return scan_layer_patterns("utils", _PATTERNS, tag="utils")
