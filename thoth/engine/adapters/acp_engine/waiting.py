"""Permission requests that wait for the Harness's answer. Used on the loop
thread only."""

from __future__ import annotations

import asyncio
from collections import Counter

from acp.schema import (
    AllowedOutcome,
    DeniedOutcome,
    PermissionOption,
    RequestPermissionResponse,
)


class Waiting:
    def __init__(self) -> None:
        self._held: dict[
            tuple[str, str],
            tuple[asyncio.Future[RequestPermissionResponse], list[PermissionOption]],
        ] = {}

    def hold(
        self, session: str, request: str, options: list[PermissionOption]
    ) -> asyncio.Future[RequestPermissionResponse]:
        answered = asyncio.get_running_loop().create_future()
        self._held[session, request] = (answered, options)
        return answered

    def drop(self, session: str, request: str) -> None:
        self._held.pop((session, request), None)

    async def cancel(self, session: str) -> None:
        """Answer each of the session's requests as cancelled."""
        for key in [key for key in self._held if key[0] == session]:
            answered, _ = self._held.pop(key)
            if answered.done():  # Withdrawn: its hold goes a step later.
                continue
            answered.set_result(
                RequestPermissionResponse(outcome=DeniedOutcome(outcome="cancelled"))
            )

    async def answer(self, session: str, request: str, kind: str) -> None:
        """Choose the request's option of that kind or, if the agent offers
        none, the nearest that grants no more; with neither, the request is
        cancelled, so the agent never waits."""
        held = self._held.get((session, request))
        if held is None or held[0].done():
            raise LookupError(f"no request {request} waits in {session}")
        answered, options = self._held.pop((session, request))
        offered = taken(options)
        chosen = next((offered[k] for k in _NEAREST[kind] if k in offered), None)
        outcome = (
            AllowedOutcome(outcome="selected", option_id=chosen)
            if chosen is not None
            else DeniedOutcome(outcome="cancelled")
        )
        answered.set_result(RequestPermissionResponse(outcome=outcome))


def taken(options: list[PermissionOption]) -> dict[str, str]:
    """Each kind the agent offers once, with its option. A kind offered more
    than once is not taken: Thoth cannot say which of them the person means."""
    kinds = Counter(option.kind for option in options)
    return {o.kind: o.option_id for o in options if kinds[o.kind] == 1}


#: Each kind, then the kinds that stand for it when it is not offered.
_NEAREST = {
    "allow_once": ("allow_once",),
    "allow_always": ("allow_always", "allow_once"),
    "reject_once": ("reject_once", "reject_always"),
}
