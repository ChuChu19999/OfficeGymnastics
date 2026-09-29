from __future__ import annotations
import re
from self_check._common import PatternSpec, scan_layer_patterns
from self_check.api_background_tasks import collect_errors as collect_background_tasks_errors
from self_check.api_path_params import collect_errors as collect_path_params_errors
from self_check.api_route_duplicates import collect_errors as collect_route_duplicates_errors
from self_check.api_route_order import collect_errors as collect_route_order_errors

_PATTERNS: tuple[PatternSpec, ...] = (
    (re.compile(r"\bdb\.commit\s*\("), "db.commit() запрещён — только get_db"),
    (re.compile(r"\bsession\.commit\s*\("), "session.commit() запрещён — только get_db"),
    (re.compile(r"\b(?:db|session)\.refresh\s*\("), "db.refresh() в api запрещён"),
    (re.compile(r"^\s*(?:from\s+httpx\b|import\s+httpx\b)", re.MULTILINE), "httpx запрещён"),
    (
        re.compile(r"^\s*(?:from\s+repositories\b|import\s+repositories\b)", re.MULTILINE),
        "api не импортирует repositories",
    ),
    (re.compile(r"^\s*from\s+models\b", re.MULTILINE), "api не импортирует models"),
    (re.compile(r"^\s*(?:from\s+utils\b|import\s+utils\b)", re.MULTILINE), "api не импортирует utils"),
    (re.compile(r"\braise\s+NotFoundError\b"), "NotFoundError в api запрещён — только service"),
)


def collect_errors() -> list[str]:
    """Собрать нарушения self-check для api."""
    errors = scan_layer_patterns("api", _PATTERNS, tag="api")
    errors.extend(collect_route_order_errors())
    errors.extend(collect_route_duplicates_errors())
    errors.extend(collect_path_params_errors())
    errors.extend(collect_background_tasks_errors())
    return errors
