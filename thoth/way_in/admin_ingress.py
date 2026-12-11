from collections.abc import Callable, Sequence

from thoth.conversations import AdminOpened, Change
from thoth.permissions import AdminCall, AdminRequests


class AdminIngress:
    """The local helper's request, distinct from the Screen client port."""

    def __init__(
        self, requests: AdminRequests, report: Callable[[Change], None]
    ) -> None:
        self._requests = requests
        self._report = report

    def ask(
        self,
        caller: int,
        command: Sequence[str],
        call: AdminCall,
        *,
        engines: frozenset[int],
        known: Callable[[str], bool],
    ) -> None:
        shown = self._requests.ask(caller, command, call, engines=engines, known=known)
        if shown is not None:
            self._report(AdminOpened(shown.session, shown.request))
