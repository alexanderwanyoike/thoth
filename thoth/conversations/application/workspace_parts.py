from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from osiris.platform import CommandRunner

from thoth.accounts import ModelInfo
from thoth.connectors import State
from thoth.conversations.domain import Conversation
from thoth.conversations.ports import Contexts
from thoth.engine import ModelRef
from thoth.programs import ProgramCatalog


@dataclass(frozen=True)
class WorkspaceParts:
    home: Path
    folder: Callable[[str], Path | None]
    conversation: Callable[[str], Conversation | None]
    runner: Callable[[], CommandRunner]
    catalog: Callable[[], ProgramCatalog]
    worked: Callable[[str], list[str]]
    connector_states: Callable[[Path], dict[str, State]]
    contexts: Callable[[], Contexts]
    models: Callable[[], list[ModelInfo]]
    default_model: Callable[[], ModelRef | None]
    project_files: Callable[[Path], list[Path]]
