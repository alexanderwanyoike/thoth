from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING

from osiris.platform import FileSystem

from thoth.engine import ModelRef
from thoth.settings import Models, save_models

if TYPE_CHECKING:
    # Defined in the module's __init__, which imports this one.
    from thoth.accounts import ModelInfo


class ModelSelection:
    def __init__(
        self,
        files: FileSystem,
        home: Path,
        models: Models,
        use: Callable[[str | None, ModelRef], None],
    ) -> None:
        self._files = files
        self._home = home
        self._models = models
        self._use = use
        self._choosing = Lock()

    def settings(self) -> Models:
        return self._models

    def choose_model(self, session: str | None, model: ModelRef) -> Models:
        with self._choosing:
            # Kept only once the Engine has taken it: a failed switch must not
            # leave the default on a model that never took effect.
            self._use(session, model)
            chosen = Models(model, self._models.fallback)
            save_models(self._files, self._home, chosen)
            self._models = chosen
            return chosen

    def keep_listed(self, models: Iterable[ModelInfo]) -> None:
        """Drop a saved level the default model does not list in ``models``,
        which a hand edit or the Provider can leave behind; a model missing
        from ``models`` keeps its level."""
        default = self._models.default
        if default is None or default.variant is None:
            return
        info = next((m for m in models if m.ref == default.at(None)), None)
        if info is not None and (listed := default.within(info.variants)) != default:
            self.choose_model(None, listed)
