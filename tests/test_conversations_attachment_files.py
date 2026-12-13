"""Thoth keeps its own copy of each image or video the person attaches, in its
data and not in their Project."""

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from osiris.platform import RealFileSystem

from thoth.conversations.adapters.attachment_files import (
    ATTACHMENTS,
    AttachmentFiles,
)
from thoth.engine import Attachment

DAY = 24 * 60 * 60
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
    assert (kept.mime, kept.name, kept.size) == (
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


def test_unsent_copies_older_than_a_day_are_forgotten(tmp_path: Path) -> None:
    source = tmp_path / "shot.png"
    source.write_bytes(PNG)
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    old = store.keep(source, "image/png", "old.png")
    new = store.keep(source, "image/png", "new.png")
    now = new.path.stat().st_mtime
    os.utime(old.path, (now - DAY - 1, now - DAY - 1))
    os.utime(new.path, (now - DAY + 60, now - DAY + 60))

    store.forget_old_unsent(now)

    assert not old.path.exists()
    assert new.path.exists()


def test_forgetting_before_anything_was_kept_does_nothing(tmp_path: Path) -> None:
    AttachmentFiles(RealFileSystem(), tmp_path).forget_old_unsent(0.0)

    assert not (tmp_path / ATTACHMENTS).exists()


def test_an_old_file_attached_now_is_not_forgotten(tmp_path: Path) -> None:
    source = tmp_path / "holiday.png"
    source.write_bytes(PNG)
    os.utime(source, (0, 0))
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")

    kept = store.keep(source, "image/png", "holiday.png")
    store.forget_old_unsent(time.time())

    assert kept.path.exists()


def test_a_file_that_is_not_a_regular_file_is_refused_at_once(tmp_path: Path) -> None:
    """Reading a pipe waits for a writer that may never come, and the
    service's worker would wait with it."""
    pipe = tmp_path / "pipe"
    os.mkfifo(pipe)

    with ThreadPoolExecutor(max_workers=1) as worker:
        reading = worker.submit(AttachmentFiles(RealFileSystem(), tmp_path).head, pipe)
        try:
            with pytest.raises(
                ValueError, match=r"^Thoth can attach images and videos only$"
            ):
                reading.result(timeout=5)
        finally:
            if reading.running():
                # Let a head that waits on the pipe go, so the test fails
                # rather than hangs.
                os.close(os.open(pipe, os.O_WRONLY | os.O_NONBLOCK))


def test_an_odd_entry_among_the_unsent_copies_does_not_stop_the_sweep(
    tmp_path: Path,
) -> None:
    """The sweep runs as the service starts; an error there would stop the
    service from starting at all."""
    home = tmp_path / "home"
    unsent = home / ATTACHMENTS / "unsent"
    (unsent / "folder").mkdir(parents=True)
    (unsent / "dangling").symlink_to(tmp_path / "gone")
    (old := unsent / "old").write_bytes(PNG)
    os.utime(old, (0, 0))

    AttachmentFiles(RealFileSystem(), home).forget_old_unsent(time.time())

    assert not old.exists()
    assert (unsent / "folder").is_dir()


def test_a_folder_is_refused_as_not_attachable(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"^Thoth can attach images and videos only$"):
        AttachmentFiles(RealFileSystem(), tmp_path).head(tmp_path)


def test_a_kept_file_is_found_again_by_its_id(tmp_path: Path) -> None:
    source = tmp_path / "shot.png"
    source.write_bytes(PNG + b"pixels")
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    kept = store.keep(source, "image/png", "shot.png")

    assert store.find(kept.id, "shot.png") == kept


@pytest.mark.parametrize(
    "id_", ("0" * 32, "../../../etc/passwd", "", "ABCDEF" + "0" * 26, "a" * 31)
)
def test_an_id_this_store_did_not_give_finds_nothing(tmp_path: Path, id_: str) -> None:
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    (tmp_path / "home" / ATTACHMENTS / "unsent").mkdir(parents=True)

    assert store.find(id_, "shot.png") is None


def test_a_link_in_the_store_is_not_a_kept_file(tmp_path: Path) -> None:
    """Only the copies the store wrote are sent, never a file a link points to."""
    secret = tmp_path / "secret.png"
    secret.write_bytes(PNG)
    unsent = tmp_path / "home" / ATTACHMENTS / "unsent"
    unsent.mkdir(parents=True)
    (unsent / ("a" * 32)).symlink_to(secret)

    assert (
        AttachmentFiles(RealFileSystem(), tmp_path / "home").find("a" * 32, "x") is None
    )


def test_a_copy_that_cannot_be_read_is_no_kept_copy(tmp_path: Path) -> None:
    """Gone or unreadable between the check and the read, it is the same:
    there is nothing Thoth can send."""
    source = tmp_path / "shot.png"
    source.write_bytes(PNG + b"pixels")
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    kept = store.keep(source, "image/png", "shot.png")
    kept.path.chmod(0)

    assert store.find(kept.id, "shot.png") is None


@pytest.mark.parametrize("entry", ("folder", "text"))
def test_what_is_not_an_image_or_a_video_under_an_id_is_no_kept_copy(
    tmp_path: Path, entry: str
) -> None:
    """Something else put in the store's folder is never sent as a picture."""
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    source = tmp_path / "shot.png"
    source.write_bytes(PNG + b"pixels")
    kept = store.keep(source, "image/png", "shot.png")
    odd = kept.path.with_name("b" * 32)
    if entry == "folder":
        odd.mkdir()
    else:
        odd.write_text("not a picture")

    assert store.find(odd.name, "shot.png") is None


def sent_copy(
    tmp_path: Path, name: str = "shot.png"
) -> tuple[AttachmentFiles, Attachment]:
    source = tmp_path / name
    source.write_bytes(PNG + b"pixels")
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    return store, store.keep(source, "image/png", name)


def test_a_sent_copy_moves_into_its_conversations_folder(tmp_path: Path) -> None:
    """Unsent copies are dropped after a day; a sent one stays with its
    Conversation."""
    store, kept = sent_copy(tmp_path)

    store.sent("ses_1", "msg_1", (kept,))

    moved = tmp_path / "home" / ATTACHMENTS / "ses_1" / kept.id
    assert moved.read_bytes() == PNG + b"pixels"
    assert not kept.path.exists()
    store.forget_old_unsent(time.time() + 2 * DAY)
    assert moved.exists()


def test_each_sent_message_is_recorded_with_its_attachments(tmp_path: Path) -> None:
    store, first = sent_copy(tmp_path, "one.png")
    second = store.keep(tmp_path / "one.png", "image/png", "two.png")

    store.sent("ses_1", "msg_1", (first,))
    store.sent("ses_1", "msg_2", (second,))

    record = json.loads(
        (tmp_path / "home" / ATTACHMENTS / "ses_1" / "sent.json").read_text()
    )
    assert record == {
        "messages": {
            "msg_1": [
                {
                    "id": first.id,
                    "mime": "image/png",
                    "name": "one.png",
                    "size": len(PNG + b"pixels"),
                }
            ],
            "msg_2": [
                {
                    "id": second.id,
                    "mime": "image/png",
                    "name": "two.png",
                    "size": len(PNG + b"pixels"),
                }
            ],
        }
    }


@pytest.mark.parametrize("session", ("", "..", "../ses_1", "ses/1", "unsent"))
def test_a_session_that_could_name_another_folder_keeps_nothing(
    tmp_path: Path, session: str
) -> None:
    """The id comes from the Engine; a folder per Conversation must stay one."""
    store, kept = sent_copy(tmp_path)

    store.sent(session, "msg_1", (kept,))

    assert kept.path.exists()
    assert sorted(p.name for p in (tmp_path / "home" / ATTACHMENTS).iterdir()) == [
        "unsent"
    ]


def test_forgetting_a_conversation_removes_its_pictures(tmp_path: Path) -> None:
    store, kept = sent_copy(tmp_path)
    other = store.keep(tmp_path / "shot.png", "image/png", "other.png")
    store.sent("ses_1", "msg_1", (kept,))
    store.sent("ses_2", "msg_1", (other,))

    store.forget("ses_1")

    assert not (tmp_path / "home" / ATTACHMENTS / "ses_1").exists()
    assert (tmp_path / "home" / ATTACHMENTS / "ses_2" / other.id).exists()


@pytest.mark.parametrize("session", ("", "..", "unsent", "ses_never_sent"))
def test_forgetting_what_is_not_a_conversations_folder_removes_nothing(
    tmp_path: Path, session: str
) -> None:
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_1", (kept,))
    unsent = store.keep(tmp_path / "shot.png", "image/png", "unsent.png")

    store.forget(session)

    assert (tmp_path / "home" / ATTACHMENTS / "ses_1" / kept.id).exists()
    assert unsent.path.exists()
