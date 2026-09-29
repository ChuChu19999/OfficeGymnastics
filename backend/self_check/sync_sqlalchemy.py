from __future__ import annotations
import re
from self_check._common import ROOT, PatternSpec, is_match_commented, iter_py_files, line_no

_LAYERS = ("core", "models", "repositories")
_PATTERNS: tuple[PatternSpec, ...] = (
    (re.compile(r"\bcreate_engine\s*\("), "синхронный create_engine запрещён — только async"),
    (re.compile(r"(?<!async_)sessionmaker\s*\("), "синхронный sessionmaker запрещён — только async_sessionmaker"),
    (re.compile(r"from\s+sqlalchemy\.orm\s+import\s+Session\b"), "синхронный Session запрещён"),
)


def collect_errors() -> list[str]:
    """Синхронный SQLAlchemy в core/models/repositories — ошибка."""
    errors: list[str] = []
    for layer in _LAYERS:
        for path in iter_py_files(layer):
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8")
            for pattern, message in _PATTERNS:
                for match in pattern.finditer(text):
                    if is_match_commented(text, match.start()):
                        continue
                    errors.append(f"[sync_sqlalchemy] {rel}:{line_no(text, match.start())}: {message}")
    return errors
