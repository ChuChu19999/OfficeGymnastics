from __future__ import annotations
import ast
import re
from self_check._common import ROOT, iter_py_files

_PARAM_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)(?::([a-zA-Z0-9_]+))?\}")
_ALLOWED_CONVERTERS = frozenset({"int", "uuid", "str", "path", "float"})
_STRING_KEY_ALLOWLIST = frozenset({"hsnils"})


def collect_errors() -> list[str]:
    """{*_id} без :int/:uuid — ошибка, кроме allowlist строковых ключей."""
    errors: list[str] = []
    for path in iter_py_files("api"):
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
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
                for match in _PARAM_RE.finditer(first.value):
                    name, converter = match.group(1), match.group(2)
                    if not name.endswith("_id"):
                        continue
                    if name in _STRING_KEY_ALLOWLIST:
                        continue
                    if converter in _ALLOWED_CONVERTERS and converter in {"int", "uuid"}:
                        continue
                    if converter is None:
                        # FastAPI-стиль: тип в аннотации параметра handler
                        annotation_ok = False
                        for arg in node.args.args:
                            if arg.arg != name or arg.annotation is None:
                                continue
                            ann = arg.annotation
                            if isinstance(ann, ast.Name) and ann.id in {"int", "UUID"}:
                                annotation_ok = True
                            if isinstance(ann, ast.Attribute) and ann.attr == "UUID":
                                annotation_ok = True
                        if annotation_ok:
                            continue
                    errors.append(
                        f"[api_path_params] {rel}:{decorator.lineno}: "
                        f"{{{name}}} без :int/:uuid и без аннотации int/UUID"
                    )
    return errors
