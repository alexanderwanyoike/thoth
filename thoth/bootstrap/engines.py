"""The Engines Thoth can rent, by name (Thoth ADR 0003). Adding one is a new
adapter and one entry here; docs/ARCHITECTURE.md says how."""

from collections.abc import Callable, Mapping

from osiris.platform import CommandRunner, FileSystem, HttpClient, Identity

from thoth.bootstrap.connection import Connected
from thoth.bootstrap.opencode import opencode_connector

#: Builds an Engine's connect, which each time finds the Engine and gives
#: what it connected to.
type Connector = Callable[
    [FileSystem, Identity, CommandRunner, HttpClient], Callable[[], Connected]
]

ENGINES: Mapping[str, Connector] = {"opencode": opencode_connector}
