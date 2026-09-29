from __future__ import annotations
import ast
from self_check._common import ROOT, iter_py_files


def collect_errors() -> list[str]:
    """Дубли method+path в одном api-файле — ошибка."""
    errors: list[str] = []
    for path in iter_py_files("api"):
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        seen: dict[tuple[str, str], int] = {}
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                func = decorator.func
                if not (isinstance(func, ast.Attribute) and func.attr in {"get", "post", "put", "patch", "delete"}):
                    continue
                if not decorator.args:
                    continue
                first = decorator.args[0]
                if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
                    continue
                key = (func.attr.upper(), first.value)
                if key in seen:
                    errors.append(
                        f"[api_route_duplicates] {rel}:{decorator.lineno}: "
                        f"дубль {key[0]} {key[1]!r} (ранее строка {seen[key]})"
                    )
                else:
                    seen[key] = decorator.lineno
    return errors
