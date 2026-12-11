import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from uuid import uuid4

from osiris.platform.processes import Processes

from thoth.permissions.application.judge import judge
from thoth.permissions.application.sudo_processes import caller_sudo
from thoth.permissions.domain import (
    EXPIRED,
    EXPIRED_REASON,
    HARNESS_GIVES_UP,
    NOT_THE_AGENTS,
    REFUSED,
    AdminOutcome,
    AdminRequest,
    CallerRefused,
    Running,
    Show,
)
from thoth.permissions.ports import AdminCall, Logs, SudoSessions


@dataclass(frozen=True)
class _Waiting:
    call: AdminCall
    request: AdminRequest
    #: The helper's process, checked again before the password leaves.
    caller: int


class AdminRequests:
    """Admin password requests from sudo's helper, each answered once
    (Osiris ADR 0018)."""

    def __init__(
        self,
        processes: Processes,
        harness: SudoSessions,
        log: Logs,
        *,
        uid: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._processes = processes
        self._harness = harness
        self._log = log
        self._uid = uid
        self._clock = clock
        self._waiting: dict[str, _Waiting] = {}

    def ask(
        self,
        caller: int,
        command: Sequence[str],
        call: AdminCall,
        *,
        engines: frozenset[int],
        known: Callable[[str], bool],
    ) -> Show | None:
        """Judge a request from the process ``caller``: the card to show in a
        Conversation ``known`` has, or None when it was answered at once."""
        verdict = judge(
            self._processes,
            caller,
            command,
            uid=self._uid,
            running=Running(engines, self._harness.running_sudo()),
        )
        if isinstance(verdict, CallerRefused):
            call.refuse(REFUSED, verdict.reason)
            return None
        if not isinstance(verdict, Show) or not known(verdict.session):
            call.refuse(NOT_THE_AGENTS, "not a command Osiris is running")
            return None
        if verdict.session in self._waiting:
            call.deny()
            return None
        request = replace(
            verdict.request,
            expires_at=self._clock() + HARNESS_GIVES_UP,
            request_id=uuid4().hex,
        )
        self._waiting[verdict.session] = _Waiting(call, request, caller)
        return Show(request, verdict.session)

    def answer(
        self, session: str, password: str | None, request_id: str | None = None
    ) -> AdminOutcome:
        """Answer a waiting request once: with the password, or refused when
        it is None. The password goes to the helper and is not kept."""
        current = self._waiting.get(session)
        if current is None or (
            request_id is not None and current.request.request_id != request_id
        ):
            return AdminOutcome.MISSING
        if self.expire(session):
            return AdminOutcome.EXPIRED
        waiting = self._waiting.pop(session, None)
        if waiting is None:
            return AdminOutcome.MISSING
        # The helper may have been attached to while the card waited.
        if caller_sudo(self._processes, waiting.caller, uid=self._uid) is None:
            password = None
        if password is None:
            waiting.call.deny()
        else:
            waiting.call.allow(password)
        self._log.write(
            "admin",
            session=session,
            command=list(waiting.request.command),
            user=waiting.request.user,
            approved=password is not None,
        )
        return AdminOutcome.ANSWERED

    def sudo_waits(self, session: str) -> bool:
        """Whether the sudo behind the session's request still waits on its
        helper, which can outlive the answer that ran it."""
        waiting = self._waiting.get(session)
        return (
            waiting is not None
            and caller_sudo(self._processes, waiting.caller, uid=self._uid) is not None
        )

    def expire(self, session: str) -> bool:
        waiting = self._waiting.get(session)
        if waiting is None or waiting.request.expires_at is None:
            return False
        if self._clock() < waiting.request.expires_at:
            return False
        del self._waiting[session]
        waiting.call.refuse(EXPIRED, EXPIRED_REASON)
        self._log.write(
            "admin",
            session=session,
            command=list(waiting.request.command),
            user=waiting.request.user,
            approved=False,
            expired=True,
        )
        return True
