from collections.abc import Iterator
from typing import Any, Protocol


class ServiceTransport(Protocol):
    def request(self, method: str, path: str, body: object | None = None) -> Any: ...

    def lines(self, path: str) -> Iterator[str]: ...
