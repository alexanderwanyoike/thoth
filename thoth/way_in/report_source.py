from collections.abc import Callable
from typing import Protocol


class ReportSource[T](Protocol):
    def subscribe(self, *subscribers: Callable[[T], None]) -> None: ...
