from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from osiris.platform import CommandRunner

from thoth.accounts import ModelInfo
from thoth.conversations import Contexts, LiveConversations
from thoth.engine import ModelRef
from thoth.programs import ProgramCatalog
from thoth.way_in.connectors_client import ConnectorsClient


@dataclass(frozen=True)
class WorkspaceParts:
    home: Path
    folder: Callable[[str], Path | None]
    live: LiveConversations
    runner: Callable[[], CommandRunner]
    catalog: Callable[[], ProgramCatalog]
    worked: Callable[[str], list[str]]
    connectors: ConnectorsClient
    contexts: Callable[[], Contexts]
    models: Callable[[], list[ModelInfo]]
    default_model: Callable[[], ModelRef | None]
