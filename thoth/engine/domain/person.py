"""Whether a person asked for the call under way."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

# A context variable, not a flag: each asking thread has its own, so one
# person's question never lets another caller through.
_ASKED: ContextVar[bool] = ContextVar("a_person_asked", default=False)


@contextmanager
def a_person_asks() -> Iterator[None]:
    """The calls made inside are a person's: their question, queued message
    or Send now."""
    token = _ASKED.set(True)
    try:
        yield
    finally:
        _ASKED.reset(token)


def asked_by_a_person() -> bool:
    return _ASKED.get()
