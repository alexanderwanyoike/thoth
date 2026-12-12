"""Permission requests that wait for the Harness's answer. Used on the loop
thread only."""

from __future__ import annotations

import asyncio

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

    async def cancel(self, session: str) -> None:
        """Answer each of the session's requests as cancelled."""
        for key in [key for key in self._held if key[0] == session]:
            answered, _ = self._held.pop(key)
            answered.set_result(
                RequestPermissionResponse(outcome=DeniedOutcome(outcome="cancelled"))
            )

    async def answer(self, session: str, request: str, kind: str) -> None:
        """Choose the request's option of that kind."""
        answered, options = self._held.pop((session, request))
        chosen = next(option for option in options if option.kind == kind)
        answered.set_result(
            RequestPermissionResponse(
                outcome=AllowedOutcome(outcome="selected", option_id=chosen.option_id)
            )
        )
