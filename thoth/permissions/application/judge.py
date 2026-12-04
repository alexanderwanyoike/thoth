"""What the Harness does with an admin password request from the helper
(ADR 0018).

The agent's sudo runs with ``-A``, so sudo runs the askpass helper, which asks
the Harness over D-Bus; the Harness shows an admin password card in the
Conversation whose command it is. The permissions module decides; the helper
and the window only draw and carry the answer.
"""

from __future__ import annotations

from collections.abc import Sequence

from osiris.platform.processes import Processes

from thoth.permissions.application.sudo_processes import caller_sudo, descends_from
from thoth.permissions.domain import (
    CallerRefused,
    NotTheAgents,
    Show,
    Verdict,
    request_of,
)


def judge(
    processes: Processes,
    caller: int,
    sent: Sequence[str],
    *,
    uid: int,
    engine: int | None,
    session: str | None,
) -> Verdict:
    """What the Harness does with a request from the D-Bus caller ``caller``
    naming the command ``sent``, given the Engine's process and the session
    whose command runs sudo."""
    sudo = caller_sudo(processes, caller, uid=uid)
    if sudo is None:
        return CallerRefused("the caller is not the askpass helper of a root sudo")
    request = request_of(sudo.cmdline)
    if tuple(sent) != request.command:
        return CallerRefused("the command named is not the one sudo runs")
    if session is None or not descends_from(processes, sudo.pid, engine):
        return NotTheAgents(request)
    return Show(request, session)
