from __future__ import annotations
import ast
from self_check._common import ROOT, iter_py_files


def _route_paths(node: ast.AST) -> list[tuple[int, str, str]]:
    """Вернуть (lineno, method, path) для декораторов роутера."""
    results: list[tuple[int, str, str]] = []
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return results
    for decorator in node.decorator_list:
        if not isinstance(decorator, ast.Call):
            continue
        func = decorator.func
        method = None
        if isinstance(func, ast.Attribute) and func.attr in {"get", "post", "put", "patch", "delete"}:
            method = func.attr.upper()
        if method is None or not decorator.args:
            continue
        first = decorator.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            results.append((decorator.lineno, method, first.value))
    return results


def _path_segments(path: str) -> list[str]:
    return [segment for segment in path.strip("/").split("/") if segment]


def _is_param(segment: str) -> bool:
    return segment.startswith("{") and segment.endswith("}")


def collect_errors() -> list[str]:
    """Литеральный сегмент после {param} на той же глубине пути — ошибка."""
    errors: list[str] = []
    for path in iter_py_files("api"):
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        routes: list[tuple[int, str, list[str]]] = []
        for node in ast.walk(tree):
            for lineno, _method, route_path in _route_paths(node):
                routes.append((lineno, route_path, _path_segments(route_path)))
        by_depth: dict[int, list[tuple[int, str, list[str]]]] = {}
        for item in routes:
            by_depth.setdefault(len(item[2]), []).append(item)
        for depth_routes in by_depth.values():
            ordered = sorted(depth_routes, key=lambda item: item[0])
            for i, (lineno, route_path, segments) in enumerate(ordered):
                for j in range(i):
                    _prev_lineno, prev_path, prev_segments = ordered[j]
                    if len(prev_segments) != len(segments):
                        continue
                    diverge = None
                    for idx, (left, right) in enumerate(zip(prev_segments, segments, strict=True)):
                        if left != right:
                            diverge = idx
                            break
                    if diverge is None:
                        continue
                    if (
                        _is_param(prev_segments[diverge])
                        and not _is_param(segments[diverge])
                        and prev_segments[:diverge] == segments[:diverge]
                    ):
                        errors.append(
                            f"[api_route_order] {rel}:{lineno}: "
                            f"литеральный путь {route_path!r} после параметрического {prev_path!r}"
                        )
    return errors
