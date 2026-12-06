from collections.abc import Callable
from pathlib import Path

from osiris.platform import FileSystem

from thoth.engine import ModelRef
from thoth.settings import Models, save_models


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

    def settings(self) -> Models:
        return self._models

    def keep_model(self, model: ModelRef) -> Models:
        chosen = Models(model, self._models.fallback)
        save_models(self._files, self._home, chosen)
        self._models = chosen
        return chosen

    def use_model(self, session: str | None, model: ModelRef) -> None:
        self._use(session, model)
