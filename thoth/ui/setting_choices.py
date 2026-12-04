"""The person's choices the Models tab of Settings shows beside the
Providers."""

from collections.abc import Callable
from dataclasses import dataclass

from thoth.engine import ModelRef


@dataclass(frozen=True)
class SettingChoices:
    """The Default model and Auto mode as they are, and what changing each
    does; a choice with nothing to do is shown and kept nowhere."""

    default_model: ModelRef | None = None
    on_default_model: Callable[[ModelRef], None] | None = None
    auto_mode: bool = False
    on_auto_mode: Callable[[bool], None] | None = None
