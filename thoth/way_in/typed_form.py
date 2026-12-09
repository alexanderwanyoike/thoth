from typing import TypedDict


class TypedForm[T](TypedDict):
    # Why: The protocol requires a field named type; this is not a mypy waiver.
    type: T
