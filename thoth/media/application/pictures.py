from dataclasses import dataclass
from pathlib import Path

from thoth.media.domain.default_image_model import DEFAULT_IMAGE_MODEL
from thoth.media.domain.image_model import ImageModel
from thoth.media.ports.image_maker import ImageMaker
from thoth.media.ports.model_catalog import ModelCatalog
from thoth.media.ports.model_choice import ModelChoice
from thoth.media.ports.picture_shelf import PictureShelf


@dataclass(frozen=True)
class Pictures:
    """Making the tool servers' pictures, with the Image model the person
    chose, and keeping them as theirs."""

    _maker: ImageMaker
    _catalog: ModelCatalog
    _choice: ModelChoice
    _shelf: PictureShelf

    def find(self, words: str) -> list[ImageModel]:
        return self._catalog.search(words)

    def default_image_model(self) -> str:
        return self._choice.read() or DEFAULT_IMAGE_MODEL

    def saved_choice(self) -> str:
        return self._choice.read() or ""

    def choose(self, model: str) -> None:
        """Make ``model`` the default; empty goes back to the shipped one."""
        if not model:
            self._choice.clear()
            return
        self._catalog.spec(model)
        self._choice.save(model)

    def make(self, description: str, model: str) -> bytes:
        return self._maker.make(description, model)

    def keep(self, name: str, data: bytes) -> Path:
        return self._shelf.keep(name, data)
