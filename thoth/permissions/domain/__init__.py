"""The permissions module's data: what is decided about a request, and the
admin password helper's paths and D-Bus names."""

from thoth.permissions.domain.admin_helper import (
    AGENT_SUDO,
    AGENT_SUDO_SCRIPT,
    ASK_TIMEOUT,
    BUS_NAME,
    EXPIRED,
    EXPIRED_REASON,
    HARNESS_GIVES_UP,
    HELPER,
    HELPER_ARGV,
    HELPER_SCRIPT,
    INTERFACE,
    INTERFACE_XML,
    NOT_THE_AGENTS,
    OBJECT_PATH,
    REFUSED,
    agent_environment,
    asks_itself,
)
from thoth.permissions.domain.admin_outcome import AdminOutcome
from thoth.permissions.domain.admin_request import AdminRequest, minutes_left
from thoth.permissions.domain.allowed import Allowed
from thoth.permissions.domain.answer import Answer
from thoth.permissions.domain.asking import Asking
from thoth.permissions.domain.caller_refused import CallerRefused
from thoth.permissions.domain.command_kind import SHELLS, Kind
from thoth.permissions.domain.harness_answer import HarnessAnswer
from thoth.permissions.domain.not_the_agents import NotTheAgents
from thoth.permissions.domain.refused import Refused
from thoth.permissions.domain.running import Running
from thoth.permissions.domain.show import Show
from thoth.permissions.domain.sudo_command_line import request_of

#: What the Harness decided about a ``ToolRequested``, passed on in its place.
Decision = Allowed | Refused | Asking
#: What the Harness does with an admin password request.
Verdict = CallerRefused | NotTheAgents | Show

__all__ = [
    "AGENT_SUDO",
    "AGENT_SUDO_SCRIPT",
    "ASK_TIMEOUT",
    "BUS_NAME",
    "EXPIRED",
    "EXPIRED_REASON",
    "HARNESS_GIVES_UP",
    "HELPER",
    "HELPER_ARGV",
    "HELPER_SCRIPT",
    "INTERFACE",
    "INTERFACE_XML",
    "NOT_THE_AGENTS",
    "OBJECT_PATH",
    "REFUSED",
    "SHELLS",
    "AdminOutcome",
    "AdminRequest",
    "Allowed",
    "Answer",
    "Asking",
    "CallerRefused",
    "Decision",
    "HarnessAnswer",
    "Kind",
    "NotTheAgents",
    "Refused",
    "Running",
    "Show",
    "Verdict",
    "agent_environment",
    "asks_itself",
    "minutes_left",
    "request_of",
]
