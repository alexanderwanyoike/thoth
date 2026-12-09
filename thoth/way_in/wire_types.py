from types import UnionType
from typing import Literal, Union, get_args, get_origin, get_type_hints


def fits(value: object, expected: object) -> bool:
    origin, args = get_origin(expected), get_args(expected)
    if origin in (Union, UnionType):
        return any(fits(value, each) for each in args)
    if origin is Literal:
        return value in args
    if origin is not None:
        return _collection(value, origin, args)
    if expected is float:
        return type(value) in (int, float)
    if expected in (str, int, bool):
        return type(value) is expected
    return isinstance(expected, type) and isinstance(value, expected)


def _collection(value: object, origin: object, args: tuple[object, ...]) -> bool:
    if origin is dict:
        return isinstance(value, dict) and all(
            fits(key, args[0]) and fits(item, args[1]) for key, item in value.items()
        )
    if origin in (list, frozenset) and isinstance(origin, type):
        return isinstance(value, origin) and all(fits(item, args[0]) for item in value)
    if origin is tuple and isinstance(value, tuple):
        if len(args) == 2 and args[1] is Ellipsis:
            return all(fits(item, args[0]) for item in value)
        return len(value) == len(args) and all(
            fits(item, kind) for item, kind in zip(value, args, strict=True)
        )
    return False


def checked_record(kind: type[object], values: dict[str, object]) -> object:
    hints = get_type_hints(kind)
    if values.keys() != hints.keys() or any(
        not fits(value, hints[name]) for name, value in values.items()
    ):
        raise ValueError("Invalid Way in record")
    return kind(**values)
