"""The image model a person has made their default."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FakeFileSystem, RealFileSystem

from thoth.media.adapters.model_choice_file import MODEL_FILE, FileModelChoice

HOME = Path("/home/tester")


def test_no_model_is_saved_until_the_person_chooses_one() -> None:
    assert FileModelChoice(FakeFileSystem(), HOME).read() is None


def test_a_chosen_model_reads_back_as_plain_text() -> None:
    files = FakeFileSystem()

    FileModelChoice(files, HOME).save("vendor/model")

    assert FileModelChoice(files, HOME).read() == "vendor/model"
    assert files.read(HOME / MODEL_FILE) == "vendor/model\n"


def test_a_file_that_cannot_be_read_counts_as_no_choice(tmp_path: Path) -> None:
    path = tmp_path / MODEL_FILE
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\xff\xfe")

    assert FileModelChoice(RealFileSystem(), tmp_path).read() is None
