from __future__ import annotations
from typing import Any, Union, get_args, get_origin
from pydantic import BaseModel, ValidationError
from schemas import notifications as notifications_schemas


def _unwrap_annotated(annotation: Any) -> Any:
    origin = get_origin(annotation)
    if origin is not None and getattr(origin, "__name__", "") == "Annotated":
        args = get_args(annotation)
        return args[0] if args else annotation
    return annotation


def _is_optional_str(annotation: Any) -> bool:
    annotation = _unwrap_annotated(annotation)
    origin = get_origin(annotation)
    if origin is Union:
        args = get_args(annotation)
        if type(None) not in args:
            return False
        non_none = [arg for arg in args if arg is not type(None)]
        return any(_unwrap_annotated(arg) is str for arg in non_none)
    return False


def _minimal_value(annotation: Any) -> Any:
    annotation = _unwrap_annotated(annotation)
    origin = get_origin(annotation)
    if origin is Union:
        args = [arg for arg in get_args(annotation) if arg is not type(None)]
        if args:
            return _minimal_value(args[0])
    if annotation is str or annotation is Any:
        return "x"
    if annotation is bool:
        return True
    if annotation is int:
        return 1
    if annotation is float:
        return 1.0
    if origin is list:
        return []
    text = repr(annotation)
    if "UUID" in text:
        return "11111111-1111-1111-1111-111111111111"
    if "datetime" in text:
        return "2026-01-01T00:00:00"
    if "date" in text:
        return "2026-01-01"
    if "time" in text:
        return "09:00:00"
    return "x"


def collect_errors() -> list[str]:
    """Прогнать None по optional str-полям — ловить TypeError на constraints."""
    errors: list[str] = []
    models = [
        value
        for _name, value in vars(notifications_schemas).items()
        if isinstance(value, type) and issubclass(value, BaseModel) and value is not BaseModel
    ]
    for model in models:
        optional_str_fields = [name for name, field in model.model_fields.items() if _is_optional_str(field.annotation)]
        if not optional_str_fields:
            continue
        base_payload: dict[str, Any] = {}
        for name, field in model.model_fields.items():
            if field.is_required():
                base_payload[name] = _minimal_value(field.annotation)
            else:
                base_payload[name] = None
        for field_name in optional_str_fields:
            payload = dict(base_payload)
            payload[field_name] = None
            try:
                model.model_validate(payload)
            except TypeError as exc:
                errors.append(f"[schemas_nullable] {model.__name__}.{field_name}: None ломает constraints ({exc})")
            except ValidationError:
                pass
    return errors
