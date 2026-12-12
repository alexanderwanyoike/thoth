"""Thoth's side of ACP: what the Agent CLI sends, turned into Engine events."""

from __future__ import annotations

import queue
import uuid
from collections.abc import Mapping
from typing import Any

from acp.schema import (
    AcceptElicitationResponse,
    CancelElicitationResponse,
    ElicitationFormSessionMode,
    PermissionOption,
    RequestPermissionResponse,
    ToolCallUpdate,
)

from thoth.context import ContextUse
from thoth.engine import Event, FormAnswer, FormAsked
from thoth.engine.adapters.acp_engine.forms import form_fields
from thoth.engine.adapters.acp_engine.permission_choice import CANCELLED, chosen
from thoth.engine.adapters.acp_engine.updates import UpdateReader
from thoth.engine.adapters.acp_engine.waiting import Waiting

type FormAnswered = AcceptElicitationResponse | CancelElicitationResponse

_FORM_CANCELLED = CancelElicitationResponse(action="cancel")


class ThothClient:
    """Also holds the permission requests and forms that wait for the Harness."""

    def __init__(self, events: queue.Queue[Event | None], reader: UpdateReader) -> None:
        self._events = events
        self._reader = reader
        self._permissions: Waiting[RequestPermissionResponse] = Waiting()
        self._forms: Waiting[FormAnswered] = Waiting()
        #: The options each waiting permission request offers.
        self._offered: dict[tuple[str, str], list[PermissionOption]] = {}

    async def answer(self, session: str, request: str, kind: str) -> None:
        options = self._offered.pop((session, request), [])
        self._permissions.give(session, request, chosen(options, kind))

    async def cancel(self, session: str) -> None:
        self._permissions.cancel(session)
        self._forms.cancel(session)
        for key in [key for key in self._offered if key[0] == session]:
            del self._offered[key]

    async def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> None:
        content: dict[str, str | int | float | bool | list[str]] = {
            key: list(answer) if isinstance(answer, tuple) else answer
            for key, answer in answers.items()
        }
        self._forms.give(
            session, form, AcceptElicitationResponse(action="accept", content=content)
        )

    async def create_elicitation(
        self, message: str, mode: object, **_: Any
    ) -> FormAnswered:
        """A question to the person, held until the Harness answers its form."""
        if not isinstance(mode, ElicitationFormSessionMode):
            # Thoth does not offer the others: a web page, or a form for a request.
            raise TypeError(f"no form card for {type(mode).__name__}")
        form = uuid.uuid4().hex
        fields = form_fields(message, mode.requested_schema)
        answered = self._forms.hold(mode.session_id, form, _FORM_CANCELLED)
        self._events.put(FormAsked(mode.session_id, form, fields))
        try:
            return await answered
        finally:
            self._forms.drop(mode.session_id, form)

    async def context_use(self, session: str) -> ContextUse:
        return self._reader.context_use(session)

    def asked(self, session: str, text: str) -> None:
        """Counted in the context's estimate; on the loop."""
        self._reader.asked(session, text)

    async def session_update(self, session_id: str, update: Any, **_: Any) -> None:
        if (event := self._reader.read(session_id, update)) is not None:
            self._events.put(event)

    async def request_permission(
        self,
        session_id: str,
        tool_call: ToolCallUpdate,
        options: list[PermissionOption],
        **_: Any,
    ) -> RequestPermissionResponse:
        """Held until the Harness answers the request."""
        if tool_call.kind == "switch_mode":
            # Always here switches the agent's mode instead of saving a rule;
            # Thoth's Auto mode stays Thoth's.
            options = [option for option in options if option.kind != "allow_always"]
        requested = self._reader.requested(session_id, tool_call, options)
        answered = self._permissions.hold(session_id, requested.request, CANCELLED)
        self._offered[session_id, requested.request] = options
        self._events.put(requested)
        try:
            return await answered
        finally:
            # Answered, or withdrawn by the agent: either way it waits no more.
            self._permissions.drop(session_id, requested.request)
