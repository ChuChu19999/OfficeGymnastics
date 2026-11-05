from __future__ import annotations
import ast
from self_check._common import ROOT, iter_py_files

_WRITE_PREFIXES = ("create_", "update_")
_REFETCH_NAMES = frozenset(
    {
        "require_kind_by_id",
        "require_payload_by_id",
        "require_file_by_id",
        "require_schedule_by_id",
        "require_exclusion_by_id",
        "refresh_entity",
        "get_payload_by_id",
        "get_kind_by_id",
        "get_file_by_id",
        "get_schedule_by_id",
        "get_exclusion_by_id",
    }
)
_FLUSH_NAMES = frozenset(
    {
        "flush_entity",
        "add_and_flush",
        "create_kind",
        "create_payload",
        "create_file",
        "create_schedule",
        "create_exclusion",
        "create_delivery",
    }
)


def _calls_named(tree: ast.AST, names: frozenset[str]) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in names:
                return True
            if isinstance(func, ast.Attribute) and func.attr in names:
                return True
    return False


def _has_attribute_names_refresh(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        is_refresh = (isinstance(func, ast.Attribute) and func.attr == "refresh") or (
            isinstance(func, ast.Name) and func.id == "refresh"
        )
        if not is_refresh:
            continue
        for keyword in node.keywords:
            if keyword.arg == "attribute_names":
                return True
    return False


def collect_errors() -> list[str]:
    """После flush в create_*/update_* нужен re-fetch; attribute_names refresh запрещён."""
    errors: list[str] = []
    for path in iter_py_files("services"):
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith(_WRITE_PREFIXES):
                continue
            if _has_attribute_names_refresh(node):
                errors.append(
                    f"[services_update_flush] {rel}:{node.lineno}: "
                    f"{node.name}: запрещён db.refresh(..., attribute_names=...)"
                )
            if not _calls_named(node, _FLUSH_NAMES):
                continue
            has_flush_entity = _calls_named(node, frozenset({"flush_entity"}))
            has_refetch = _calls_named(node, _REFETCH_NAMES)
            has_repo_create = _calls_named(
                node,
                frozenset(
                    {
                        "create_kind",
                        "create_payload",
                        "create_file",
                        "create_schedule",
                        "create_exclusion",
                        "create_delivery",
                    }
                ),
            )
            if has_flush_entity and not has_refetch and not has_repo_create:
                errors.append(
                    f"[services_update_flush] {rel}:{node.lineno}: "
                    f"{node.name}: после flush_entity нужен require_*/refresh_entity"
                )
            elif not has_refetch and not has_repo_create and not has_flush_entity:
                errors.append(
                    f"[services_update_flush] {rel}:{node.lineno}: {node.name}: после записи нужен re-fetch ORM"
                )
    return errors
