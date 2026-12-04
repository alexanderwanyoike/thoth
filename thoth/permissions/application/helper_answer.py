"""The password the askpass helper hands to sudo."""

from __future__ import annotations

from collections.abc import Callable

from osiris.platform.processes import Processes

from thoth.permissions.application.sudo_processes import asking_program, asking_sudo
from thoth.permissions.domain import (
    AdminRequest,
    HarnessAnswer,
    asks_itself,
    request_of,
)


def helper_answer(
    processes: Processes,
    helper: int,
    *,
    ask_harness: Callable[[AdminRequest], HarnessAnswer],
    ask_person: Callable[[str, AdminRequest], str | None],
) -> str | None:
    """The password the helper ``helper`` hands to sudo, or None for none."""
    sudo = asking_sudo(processes, helper)
    if sudo is None:
        return None
    request = request_of(sudo.cmdline)
    answer = ask_harness(request)
    if answer.error is None:
        return answer.password
    if asks_itself(answer.error):
        return ask_person(asking_program(processes, sudo), request)
    return None
