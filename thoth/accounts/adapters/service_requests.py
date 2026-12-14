from typing import Any, Protocol


class ServiceRequests(Protocol):
    """Calls to opencode's service, which fail with Engine errors."""

    def request(self, method: str, path: str, body: object | None = None) -> Any: ...
