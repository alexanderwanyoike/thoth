from collections.abc import Callable
from pathlib import Path
from threading import Lock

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
        self._choosing = Lock()

    def settings(self) -> Models:
        return self._models

    def choose_model(self, session: str | None, model: ModelRef) -> Models:
        """The model of the named Conversation, or with none the Default
        model that new Conversations open on."""
        with self._choosing:
            if session is not None:
                self._use(session, model)
                return self._models
            chosen = Models(model, self._models.fallback)
            save_models(self._files, self._home, chosen)
            self._models = chosen
            return chosen
