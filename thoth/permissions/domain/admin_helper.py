"""Where the askpass helper and the agent's sudo are installed and how they
run, the D-Bus names the helper asks on and which errors make it ask
itself, how long it waits, and the environment the Engine inherits
(ADR 0018)."""

from __future__ import annotations

from collections.abc import Mapping

#: The askpass helper, root's file, which the Harness answers.
HELPER = "/usr/lib/osiris/askpass"
#: How the helper runs: its interpreter in isolated mode, so nothing in the
#: person's environment or site folder is loaded into it.
HELPER_ARGV = ("/usr/bin/python3", "-I", HELPER)
#: Where the agent's sudo is, put first on the Engine's PATH.
AGENT_BIN = "/usr/lib/osiris/agent-bin"
AGENT_SUDO = f"{AGENT_BIN}/sudo"

#: The agent's sudo: the system's, with -A so it asks through the helper even
#: with no terminal, and -k so no earlier approval is reused and nothing is
#: kept for the next command (sudo's manual, -k).
AGENT_SUDO_SCRIPT = f"""#!{" ".join(HELPER_ARGV[:2])}
import os
import sys

os.execve(
    "/usr/bin/sudo",
    ["/usr/bin/sudo", "-k", "-A", *sys.argv[1:]],
    {{**os.environ, "SUDO_ASKPASS": "{HELPER}"}},
)
"""

#: The helper as installed; what it does is thoth/ui/askpass.py.
HELPER_SCRIPT = f"""#!{" ".join(HELPER_ARGV[:2])}
import runpy

runpy.run_path("/usr/share/osiris/harness/askpass.py", run_name="__main__")
"""

#: Where the helper asks: an object on the Thoth service's own bus name, so a
#: sudo works with no window open.
BUS_NAME = "dev.osiris.Harness.Service"
OBJECT_PATH = "/dev/osiris/Harness/Admin"
INTERFACE = "dev.osiris.Harness.Admin"
INTERFACE_XML = f"""<node>
  <interface name="{INTERFACE}">
    <method name="Ask">
      <arg name="command" type="as" direction="in"/>
      <arg name="prompt" type="s" direction="in"/>
      <arg name="approved" type="b" direction="out"/>
      <arg name="password" type="s" direction="out"/>
    </method>
  </interface>
</node>
"""
#: The Harness's refusal: the caller failed its checks, so nothing is shown.
REFUSED = f"{INTERFACE}.Refused"
EXPIRED = f"{INTERFACE}.Expired"
EXPIRED_REASON = (
    "The password card expired after 5 minutes, so the command did not run."
)
#: Not a command of the agent's: the helper asks in a dialog of its own.
NOT_THE_AGENTS = f"{INTERFACE}.NotTheAgents"
#: D-Bus errors after which the helper asks in a dialog of its own: the
#: Harness is not running, is too old to have the interface, or says the
#: command is not its agent's.
_ASK_ITSELF_AFTER = frozenset(
    {
        NOT_THE_AGENTS,
        "org.freedesktop.DBus.Error.ServiceUnknown",
        "org.freedesktop.DBus.Error.NameHasNoOwner",
        "org.freedesktop.DBus.Error.UnknownObject",
        "org.freedesktop.DBus.Error.UnknownMethod",
    }
)


def asks_itself(error: str | None) -> bool:
    """Whether the helper, having asked the Harness and got the D-Bus error
    ``error``, asks the person itself."""
    return error in _ASK_ITSELF_AFTER


#: How long the helper waits for the person, in seconds.
ASK_TIMEOUT = 300
HARNESS_GIVES_UP = ASK_TIMEOUT - 10


def agent_environment(env: Mapping[str, str]) -> dict[str, str]:
    """``env`` as the Engine is to inherit it: the agent's sudo found first,
    and any other ``sudo -A`` in its commands asking through the helper."""
    folders = [f for f in env.get("PATH", "").split(":") if f and f != AGENT_BIN]
    return {**env, "PATH": ":".join([AGENT_BIN, *folders]), "SUDO_ASKPASS": HELPER}
