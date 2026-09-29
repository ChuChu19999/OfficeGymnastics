from __future__ import annotations
import re
from self_check._common import PatternSpec, scan_layer_patterns

_PATTERNS: tuple[PatternSpec, ...] = (
    (
        re.compile(r"^\s*(?:from\s+(?:api|services|schemas)\b|import\s+(?:api|services|schemas)\b)", re.MULTILINE),
        "repositories не импортирует api/services/schemas",
    ),
    (re.compile(r"\bdb\.commit\s*\("), "commit в repository запрещён — только flush"),
    (re.compile(r"\braise\s+NotFoundError\b"), "NotFoundError в repository запрещён — только service"),
)


def collect_errors() -> list[str]:
    """Собрать нарушения self-check для repositories."""
    return scan_layer_patterns("repositories", _PATTERNS, tag="repositories")
