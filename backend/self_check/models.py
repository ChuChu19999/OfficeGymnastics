from __future__ import annotations
import re
from self_check._common import PatternSpec, scan_layer_patterns

_PATTERNS: tuple[PatternSpec, ...] = (
    (
        re.compile(
            r"^\s*(?:from\s+(?:schemas|services|repositories|api)\b|import\s+(?:schemas|services|repositories|api)\b)",
            re.MULTILINE,
        ),
        "models не импортирует schemas/services/repositories/api",
    ),
)


def collect_errors() -> list[str]:
    """Собрать нарушения self-check для models."""
    return scan_layer_patterns("models", _PATTERNS, tag="models")
