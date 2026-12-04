"""The Engines Thoth can rent, by name (Thoth ADR 0003). Adding one is a new
adapter and one entry here; docs/ARCHITECTURE.md says how."""

from collections.abc import Callable, Mapping

from osiris.platform import CommandRunner, FileSystem, HttpClient, Identity

from thoth.bootstrap.connection import Connected
from thoth.bootstrap.opencode import opencode_connector

#: What each connect to an Engine gives, from what the composition root has.
type Connector = Callable[
    [FileSystem, Identity, CommandRunner, HttpClient], Callable[[], Connected]
]

ENGINES: Mapping[str, Connector] = {"opencode": opencode_connector}


class UnknownEngine(LookupError):
    pass


def engine_named(name: str) -> Connector:
    try:
        return ENGINES[name]
    except KeyError:
        known = ", ".join(sorted(ENGINES))
        raise UnknownEngine(f"No Engine is called {name}; there is {known}") from None
