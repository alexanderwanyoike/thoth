from collections.abc import Callable, Sequence
from dataclasses import dataclass

from osiris.platform.processes import Processes

from thoth.permissions.application.judge import judge
from thoth.permissions.application.sudo_processes import caller_sudo
from thoth.permissions.domain import (
    NOT_THE_AGENTS,
    REFUSED,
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
        self, processes: Processes, harness: SudoSessions, log: Logs, *, uid: int
    ) -> None:
        self._processes = processes
        self._harness = harness
        self._log = log
        self._uid = uid
        self._waiting: dict[str, _Waiting] = {}

    def ask(
        self,
        caller: int,
        command: Sequence[str],
        call: AdminCall,
        *,
        engine: int | None,
        known: Callable[[str], bool],
    ) -> Show | None:
        """Judge a request from the process ``caller``: the card to show in a
        Conversation ``known`` has, or None when it was answered at once."""
        verdict = judge(
            self._processes,
            caller,
            command,
            uid=self._uid,
            running=Running(engine, self._harness.running_sudo()),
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
        self._waiting[verdict.session] = _Waiting(call, verdict.request, caller)
        return verdict

    def answer(self, session: str, password: str | None) -> bool:
        """Answer a waiting request once: with the password, or refused when
        it is None. The password goes to the helper and is not kept. False
        when nothing waits."""
        waiting = self._waiting.pop(session, None)
        if waiting is None:
            return False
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
        return True
