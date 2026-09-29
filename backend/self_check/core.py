from __future__ import annotations
import re
from self_check._common import ROOT, is_match_commented, iter_py_files, line_no
from self_check.sync_sqlalchemy import collect_errors as collect_sync_sqlalchemy_errors

_PATTERN = re.compile(
    r"^\s*(?:from\s+(?:api|services|repositories|schemas)\b|import\s+(?:api|services|repositories|schemas)\b)",
    re.MULTILINE,
)
_ALLOW = frozenset({"core/deps.py"})


def collect_errors() -> list[str]:
    """Собрать нарушения self-check для core."""
    errors: list[str] = []
    for path in iter_py_files("core"):
        rel = path.relative_to(ROOT).as_posix()
        if rel in _ALLOW:
            continue
        text = path.read_text(encoding="utf-8")
        for match in _PATTERN.finditer(text):
            if is_match_commented(text, match.start()):
                continue
            errors.append(
                f"[core] {rel}:{line_no(text, match.start())}: "
                "core не импортирует api/services/repositories/schemas (кроме deps)"
            )
    errors.extend(collect_sync_sqlalchemy_errors())
    return errors
