from collections.abc import Iterator
from typing import Any

from osiris.platform import HttpClient, HttpError

from thoth.engine.adapters.opencode.errors import engine_error
from thoth.engine.adapters.opencode.service import Service


class ServiceClient:
    """Calls to opencode's service, signed, with its HTTP errors told as
    Engine errors. The Engine and the Providers adapters share it."""

    def __init__(self, http: HttpClient, service: Service) -> None:
        self._http = http
        self._service = service

    def request(self, method: str, path: str, body: object | None = None) -> Any:
        try:
            return self._http.request(
                method,
                self._service.url + path,
                body=body,
                headers=self._service.headers(),
            )
        except HttpError as error:
            raise engine_error(error) from error

    def lines(self, path: str) -> Iterator[str]:
        try:
            yield from self._http.lines(
                self._service.url + path, headers=self._service.headers()
            )
        except HttpError as error:
            raise engine_error(error) from error
