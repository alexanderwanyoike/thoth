from collections.abc import Callable

from thoth.engine import Event
from thoth.permissions import Requests


class RestoreWaiting:
    def __init__(
        self, requests: Callable[[], Requests], heard: Callable[[Event], None]
    ) -> None:
        self._requests = requests
        self._heard = heard

    def __call__(self, session: str) -> None:
        for event in self._requests().waiting(session):
            self._heard(event)
