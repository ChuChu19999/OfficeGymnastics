from __future__ import annotations
import ast
from self_check._common import ROOT, iter_py_files


def _annotation_mentions_db_session(annotation: ast.AST | None) -> bool:
    if annotation is None:
        return False
    for node in ast.walk(annotation):
        if isinstance(node, ast.Name) and node.id in {"DbSession", "AsyncSession"}:
            return True
        if isinstance(node, ast.Attribute) and node.attr in {"DbSession", "AsyncSession"}:
            return True
    return False


def collect_errors() -> list[str]:
    """BackgroundTasks вместе с request-scoped DbSession в одном handler — ошибка."""
    errors: list[str] = []
    for path in iter_py_files("api"):
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            has_background = False
            has_db = False
            for arg in node.args.args + node.args.kwonlyargs:
                if arg.arg in {"background_tasks", "background"}:
                    has_background = True
                if _annotation_mentions_db_session(arg.annotation) or arg.arg == "db":
                    has_db = True
                if arg.annotation is not None:
                    for node_ann in ast.walk(arg.annotation):
                        if isinstance(node_ann, ast.Name) and node_ann.id == "BackgroundTasks":
                            has_background = True
            if has_background and has_db:
                errors.append(
                    f"[api_background_tasks] {rel}:{node.lineno}: BackgroundTasks + DbSession в одном handler запрещены"
                )
    return errors
