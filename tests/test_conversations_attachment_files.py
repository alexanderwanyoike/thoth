"""Thoth keeps its own copy of each image or video the person attaches, in its
data and not in their Project."""

from pathlib import Path

from osiris.platform import RealFileSystem

from thoth.conversations.adapters.attachment_files import (
    ATTACHMENTS,
    AttachmentFiles,
)

PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"


def test_a_kept_file_is_copied_into_thoths_data(tmp_path: Path) -> None:
    source = tmp_path / "Pictures" / "shot.png"
    source.parent.mkdir()
    source.write_bytes(PNG + b"pixels")
    home = tmp_path / "home"

    kept = AttachmentFiles(RealFileSystem(), home).keep(source, "image/png", "shot.png")

    assert kept.path.parent == home / ATTACHMENTS / "unsent"
    assert kept.path.name == kept.id
    assert kept.path.read_bytes() == PNG + b"pixels"
    assert (kept.media_type, kept.name, kept.size) == (
        "image/png",
        "shot.png",
        len(PNG + b"pixels"),
    )
    assert source.exists()


def test_the_head_is_the_files_first_bytes(tmp_path: Path) -> None:
    source = tmp_path / "shot.png"
    source.write_bytes(PNG + b"pixels" * 100)

    head = AttachmentFiles(RealFileSystem(), tmp_path).head(source)

    assert head == PNG
