"""Images and videos the person attaches to a question: what Thoth takes, and
how it keeps them."""

from pathlib import Path

import pytest

from thoth.conversations import KeepAttachment, media_type_of
from thoth.engine import Attachment

PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"


def attachment(mime: str) -> Attachment:
    return Attachment("a1", mime, "shot.png", Path("/kept/a1"), 2048)


@pytest.mark.parametrize(
    ("head", "mime"),
    (
        (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "image/png"),
        (b"\xff\xd8\xff\xe0\x00\x10JFIF", "image/jpeg"),
        (b"GIF89a\x01\x00\x01\x00", "image/gif"),
        (b"GIF87a\x01\x00\x01\x00", "image/gif"),
        (b"RIFF\x24\x00\x00\x00WEBPVP8 ", "image/webp"),
        (b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00", "video/mp4"),
        (b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00", "video/mp4"),
        (b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00", "video/quicktime"),
        (b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01", "video/webm"),
        (b"\x00\x00\x00\x18ftyp3gp4\x00\x00\x02\x00", "video/3gpp"),
        (b"\x00\x00\x00\x18ftyp3g2a\x00\x00\x00\x00", "video/3gpp2"),
        (b"\x00\x00\x00\x18ftypM4VP\x00\x00\x00\x00", "video/mp4"),
    ),
)
def test_an_image_or_a_video_is_known_by_its_first_bytes(
    head: bytes, mime: str
) -> None:
    assert media_type_of(head) == mime


@pytest.mark.parametrize(
    "head",
    (
        b"",
        b"hello, this is text",
        b"%PDF-1.7\n",
        b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00",
        b"RIFF\x24\x00\x00\x00WAVEfmt ",
        b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00",
        b"\x00\x00\x00\x18ftypmif1\x00\x00\x00\x00",
        b"\x00\x00\x00\x18ftypcrx \x00\x00\x00\x01",
    ),
)
def test_anything_else_is_not_an_image_or_a_video(head: bytes) -> None:
    assert media_type_of(head) is None


def test_an_attachment_is_an_image_or_a_video_by_its_media_type() -> None:
    assert attachment("image/png").kind == "image"
    assert attachment("image/webp").kind == "image"
    assert attachment("video/webm").kind == "video"


class FakeStore:
    def __init__(self, heads: dict[Path, bytes]) -> None:
        self.heads = heads
        self.kept: list[Path] = []
        #: The Conversation each find looked in for a sent copy.
        self.looked_in: list[str | None] = []

    def head(self, source: Path) -> bytes:
        return self.heads[source]

    def keep(self, source: Path, mime: str, name: str) -> Attachment:
        self.kept.append(source)
        return Attachment("a1", mime, name, Path("/kept/a1"), 4)

    def find(
        self, id_: str, name: str, session: str | None = None
    ) -> Attachment | None:
        self.looked_in.append(session)
        if id_ != "a1":
            return None
        return Attachment("a1", "image/png", name, Path("/kept/a1"), 4)


def test_a_kept_image_comes_back_as_an_attachment() -> None:
    store = FakeStore({Path("/run/shot"): PNG})

    kept = KeepAttachment(store).keep(Path("/run/shot"), "shot.png")

    assert kept == Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 4)
    assert store.kept == [Path("/run/shot")]


def test_a_file_that_is_not_an_image_or_a_video_is_refused_and_not_copied() -> None:
    store = FakeStore({Path("/run/notes"): b"hello"})

    with pytest.raises(ValueError, match=r"^Thoth can attach images and videos only$"):
        KeepAttachment(store).keep(Path("/run/notes"), "notes.txt")

    assert store.kept == []


def test_a_path_that_is_not_absolute_is_refused_before_it_is_read() -> None:
    """The service's own folder is not the Screen's, so a relative path would
    name another file than the one the person attached."""
    store = FakeStore({})

    with pytest.raises(ValueError, match=r"^Attach a file by its full path$"):
        KeepAttachment(store).keep(Path("shot.png"), "shot.png")

    assert store.kept == []


def test_an_attachment_sent_with_a_question_is_the_stores_own_copy() -> None:
    """What the socket says about the file is not trusted: only its id is."""
    sent = Attachment("a1", "video/mp4", "shot.png", Path("/etc/shadow"), 1)

    assert KeepAttachment(FakeStore({})).kept_copy(sent) == Attachment(
        "a1", "image/png", "shot.png", Path("/kept/a1"), 4
    )


def test_an_attachment_the_store_did_not_keep_is_refused() -> None:
    sent = Attachment("a2", "image/png", "shot.png", Path("/kept/a2"), 4)

    with pytest.raises(ValueError, match=r"^Attach shot\.png again"):
        KeepAttachment(FakeStore({})).kept_copy(sent)


def test_a_copy_a_question_names_is_looked_for_in_its_conversation() -> None:
    """A question tried again names copies already kept with it."""
    store = FakeStore({})
    sent = Attachment("a1", "image/png", "shot.png", Path("/anywhere"), 4)

    KeepAttachment(store).kept_copy(sent, "ses_1")

    assert store.looked_in == ["ses_1"]
