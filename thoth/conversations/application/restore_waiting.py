from collections.abc import Callable

from osiris.platform import HttpError

from thoth.engine import Event
from thoth.permissions import Requests


class RestoreWaiting:
    def __init__(
        self, requests: Callable[[], Requests], heard: Callable[[Event], None]
    ) -> None:
        self._requests = requests
        self._heard = heard

    def __call__(self, session: str) -> None:
        try:
            waiting = self._requests().waiting(session)
        except HttpError as error:
            if error.status == 404:
                return
            raise
        for event in waiting:
            self._heard(event)
