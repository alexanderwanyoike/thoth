"""A generated picture is the person's file, in their Pictures folder."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FakeFileSystem

from tests.test_picture_theme_tool import Catalog
from thoth.media import Pictures
from thoth.media.adapters.model_choice_file import FileModelChoice
from thoth.media.adapters.picture_folder import PictureFolder

HOME = Path("/home/tester")
FOLDER = HOME / "Pictures/Osiris"


def test_a_picture_is_kept_under_the_themes_name() -> None:
    files = FakeFileSystem()

    path = PictureFolder(files, HOME).keep("misty-forest", b"picture")

    assert path == FOLDER / "misty-forest.png"
    assert files.blobs[path] == b"picture"


def test_an_older_picture_of_that_name_is_never_overwritten() -> None:
    files = FakeFileSystem()
    first = PictureFolder(files, HOME).keep("misty-forest", b"first")

    second = PictureFolder(files, HOME).keep("misty-forest", b"second")
    third = PictureFolder(files, HOME).keep("misty-forest", b"third")

    assert second == FOLDER / "misty-forest-2.png"
    assert third == FOLDER / "misty-forest-3.png"
    assert files.blobs[first] == b"first"


def test_pictures_are_made_by_the_maker_and_kept_in_the_persons_folder() -> None:
    class Maker:
        def make(self, description: str, model: str) -> bytes:
            return f"{description}{model}".encode()

    files = FakeFileSystem()
    pictures = Pictures(
        Maker(), Catalog(), FileModelChoice(files, HOME), PictureFolder(files, HOME)
    )

    data = pictures.make("forest", "")
    path = pictures.keep("misty-forest", data)

    assert path == FOLDER / "misty-forest.png"
    assert files.blobs[path] == b"forest"
    assert pictures.make("forest by ", "vendor/model") == b"forest by vendor/model"
