"""Thoth keeps its own copy of each image or video the person attaches, in its
data and not in their Project."""

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest
from osiris.platform import RealFileSystem

from thoth.conversations.adapters.attachment_files import (
    ATTACHMENTS,
    AttachmentFiles,
)
from thoth.engine import Attachment, ToolPicture

SESSIONS = ATTACHMENTS / "sessions"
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

    assert store.find(kept.id, "shot.png", None) == kept


@pytest.mark.parametrize(
    "id_", ("0" * 32, "../../../etc/passwd", "", "ABCDEF" + "0" * 26, "a" * 31)
)
def test_an_id_this_store_did_not_give_finds_nothing(tmp_path: Path, id_: str) -> None:
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    (tmp_path / "home" / ATTACHMENTS / "unsent").mkdir(parents=True)

    assert store.find(id_, "shot.png", None) is None


def test_a_link_in_the_store_is_not_a_kept_file(tmp_path: Path) -> None:
    """Only the copies the store wrote are sent, never a file a link points to."""
    secret = tmp_path / "secret.png"
    secret.write_bytes(PNG)
    unsent = tmp_path / "home" / ATTACHMENTS / "unsent"
    unsent.mkdir(parents=True)
    (unsent / ("a" * 32)).symlink_to(secret)

    assert (
        AttachmentFiles(RealFileSystem(), tmp_path / "home").find("a" * 32, "x", None)
        is None
    )


def test_a_copy_that_cannot_be_read_is_no_kept_copy(tmp_path: Path) -> None:
    """Gone or unreadable between the check and the read, it is the same:
    there is nothing Thoth can send."""
    source = tmp_path / "shot.png"
    source.write_bytes(PNG + b"pixels")
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    kept = store.keep(source, "image/png", "shot.png")
    kept.path.chmod(0)

    assert store.find(kept.id, "shot.png", None) is None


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

    assert store.find(odd.name, "shot.png", None) is None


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

    moved = tmp_path / "home" / SESSIONS / "ses_1" / kept.id
    assert moved.read_bytes() == PNG + b"pixels"
    assert not kept.path.exists()
    store.forget_old_unsent(time.time() + 2 * DAY)
    assert moved.exists()


def recorded(tmp_path: Path, session: str, message: str) -> object:
    folder = tmp_path / "home" / SESSIONS / session / "sent"
    return json.loads((folder / f"{message}.json").read_text())


def entry(kept: Attachment) -> dict[str, object]:
    return {"id": kept.id, "mime": kept.mime, "name": kept.name, "size": kept.size}


def test_each_sent_message_is_recorded_with_its_attachments(tmp_path: Path) -> None:
    """One record a message, written once: a write cut short can cost only
    that message's pictures, never the Conversation's."""
    store, first = sent_copy(tmp_path, "one.png")
    second = store.keep(tmp_path / "one.png", "image/png", "two.png")

    store.sent("ses_1", "msg_1", (first,))
    store.sent("ses_1", "msg_2", (second,))

    assert recorded(tmp_path, "ses_1", "msg_1") == [entry(first)]
    assert recorded(tmp_path, "ses_1", "msg_2") == [entry(second)]


def test_a_broken_record_does_not_stop_a_later_message_being_kept(
    tmp_path: Path,
) -> None:
    store, kept = sent_copy(tmp_path)
    folder = tmp_path / "home" / SESSIONS / "ses_1" / "sent"
    folder.mkdir(parents=True)
    (folder / "msg_1.json").write_text('{"cut sh')

    store.sent("ses_1", "msg_2", (kept,))

    assert recorded(tmp_path, "ses_1", "msg_2") == [entry(kept)]


def test_a_picture_named_twice_in_one_question_is_kept_once(tmp_path: Path) -> None:
    """A sender on the socket may name one id twice."""
    store, kept = sent_copy(tmp_path)

    store.sent("ses_1", "msg_1", (kept, kept))

    assert (tmp_path / "home" / SESSIONS / "ses_1" / kept.id).exists()
    assert recorded(tmp_path, "ses_1", "msg_1") == [entry(kept)]


@pytest.mark.parametrize(
    "session",
    ("ses_1", "4f6c2a1e-8b0d-4a8e-9a43-2c1d5e7f9b10", "sess.1:a", "-x", "unsent"),
    ids=("opencode", "uuid", "dots and colons", "a leading dash", "unsent"),
)
def test_any_session_id_that_names_one_folder_keeps_its_pictures(
    tmp_path: Path, session: str
) -> None:
    """Engines choose their own ids; ACP allows any string."""
    store, kept = sent_copy(tmp_path)

    store.sent(session, "msg_1", (kept,))

    assert (tmp_path / "home" / SESSIONS / session / kept.id).exists()


@pytest.mark.parametrize(
    "session",
    ("", ".", "..", "../ses_1", "ses/1", "a\x00b", "\ud800", "é" * 128),
    ids=("empty", "dot", "dot dot", "up", "slash", "nul", "surrogate", "too long"),
)
def test_a_session_that_could_name_another_folder_keeps_nothing(
    tmp_path: Path, session: str
) -> None:
    """The id comes from the Engine; a folder per Conversation must stay one."""
    store, kept = sent_copy(tmp_path)

    store.sent(session, "msg_1", (kept,))

    assert kept.path.exists()
    assert not (tmp_path / "home" / SESSIONS).exists()


def test_forgetting_a_conversation_removes_its_pictures(tmp_path: Path) -> None:
    store, kept = sent_copy(tmp_path)
    other = store.keep(tmp_path / "shot.png", "image/png", "other.png")
    store.sent("ses_1", "msg_1", (kept,))
    store.sent("ses_2", "msg_1", (other,))

    store.forget("ses_1")

    assert not (tmp_path / "home" / SESSIONS / "ses_1").exists()
    assert (tmp_path / "home" / SESSIONS / "ses_2" / other.id).exists()


@pytest.mark.parametrize("session", ("", "..", "unsent", "ses_never_sent"))
def test_forgetting_what_is_not_a_conversations_folder_removes_nothing(
    tmp_path: Path, session: str
) -> None:
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_1", (kept,))
    unsent = store.keep(tmp_path / "shot.png", "image/png", "unsent.png")

    store.forget(session)

    assert (tmp_path / "home" / SESSIONS / "ses_1" / kept.id).exists()
    assert unsent.path.exists()


@pytest.mark.parametrize(
    "message",
    ("", "..", "../msg_1", "msg/1", "\ud800", "é" * 126),
    ids=("empty", "dot dot", "up", "slash", "surrogate", "too long"),
)
def test_a_message_that_could_name_another_file_keeps_nothing(
    tmp_path: Path, message: str
) -> None:
    store, kept = sent_copy(tmp_path)

    store.sent("ses_1", message, (kept,))

    assert kept.path.exists()
    assert not (tmp_path / "home" / SESSIONS / "ses_1").exists()


def test_a_copy_that_fails_partway_leaves_every_unsent_copy_in_place(
    tmp_path: Path,
) -> None:
    """Nothing moves until all is kept and recorded, so a failure costs no
    copy and the question can still be sent again."""
    store, first = sent_copy(tmp_path, "one.png")
    second = store.keep(tmp_path / "one.png", "image/png", "two.png")
    second.path.unlink()

    with pytest.raises(OSError):
        store.sent("ses_1", "msg_1", (first, second))

    assert first.path.exists()
    assert not list((tmp_path / "home" / SESSIONS).rglob("*.json"))


def test_what_each_message_was_sent_with_is_read_back(tmp_path: Path) -> None:
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_1", (kept,))

    moved = tmp_path / "home" / SESSIONS / "ses_1" / kept.id
    assert AttachmentFiles(RealFileSystem(), tmp_path / "home").sent_in("ses_1") == {
        "msg_1": (Attachment(kept.id, "image/png", "shot.png", moved, kept.size),)
    }


@pytest.mark.parametrize("session", ("ses_1", ".."))
def test_a_conversation_with_nothing_sent_has_no_pictures(
    tmp_path: Path, session: str
) -> None:
    assert AttachmentFiles(RealFileSystem(), tmp_path).sent_in(session) == {}


@pytest.mark.parametrize(
    "record",
    (
        '[{"cut sh',
        '{"id": "a"}',
        '[{"id": "../../etc/passwd", "mime": "image/png", "name": "x", "size": 1}]',
        '[{"id": 3}]',
    ),
    ids=("broken", "not a list", "an id that names another file", "wrong types"),
)
def test_a_record_that_cannot_be_trusted_gives_no_pictures(
    tmp_path: Path, record: str
) -> None:
    """A broken record must not stop the Conversation opening, and an id in it
    must not name a file outside the Conversation's folder."""
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_2", (kept,))
    folder = tmp_path / "home" / SESSIONS / "ses_1" / "sent"
    (folder / "msg_1.json").write_text(record)

    sent = store.sent_in("ses_1")

    assert not sent.get("msg_1")
    assert [each.id for each in sent["msg_2"]] == [kept.id]


def test_a_sent_copy_is_given_back_where_it_now_is(tmp_path: Path) -> None:
    """The turn on screen must point at the copy kept, not the one moved away."""
    store, kept = sent_copy(tmp_path)

    moved = store.sent("ses_1", "msg_1", (kept, kept))

    folder = tmp_path / "home" / SESSIONS / "ses_1"
    assert moved == (replace(kept, path=folder / kept.id),)


def test_a_copy_not_kept_with_its_conversation_is_given_back_as_it_was(
    tmp_path: Path,
) -> None:
    store, kept = sent_copy(tmp_path)

    assert store.sent("..", "msg_1", (kept,)) == (kept,)


def test_a_sent_copy_is_found_again_in_its_own_conversation(tmp_path: Path) -> None:
    """Trying again sends a question's pictures from where they are kept."""
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_1", (kept,))

    found = store.find(kept.id, "shot.png", "ses_1")

    assert found == replace(kept, path=tmp_path / "home" / SESSIONS / "ses_1" / kept.id)


@pytest.mark.parametrize("session", (None, "ses_2", ".."))
def test_a_sent_copy_is_not_found_from_another_conversation(
    tmp_path: Path, session: str | None
) -> None:
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_1", (kept,))

    assert store.find(kept.id, "shot.png", session) is None


def test_a_copy_sent_again_stays_where_it_is_and_is_recorded_again(
    tmp_path: Path,
) -> None:
    """Trying again sends a copy already kept with its Conversation."""
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_1", (kept,))
    found = store.find(kept.id, "shot.png", "ses_1")
    assert found is not None

    again = store.sent("ses_1", "msg_2", (found,))

    assert again == (found,)
    assert found.path.read_bytes() == PNG + b"pixels"
    assert recorded(tmp_path, "ses_1", "msg_2") == [entry(found)]


def odd_record(tmp_path: Path, make: str, kept: Attachment) -> None:
    """A record for msg_1 naming ``kept``, in a form this store never writes."""
    folder = tmp_path / "home" / SESSIONS / "ses_1" / "sent"
    record = folder / "msg_1.json"
    naming = json.dumps([entry(kept)])
    if make == "pipe":
        os.mkfifo(record)
    elif make == "link":
        target = tmp_path / "elsewhere.json"
        target.write_text(naming)
        record.symlink_to(target)
    elif make == "huge":
        record.write_text(naming[:-1] + " " * (1 << 20) + "]")
    else:
        record.write_text("[" * 200_000)


@pytest.mark.parametrize("make", ("pipe", "link", "huge", "deep"))
def test_a_record_that_is_not_one_this_store_wrote_reads_as_no_pictures(
    tmp_path: Path, make: str
) -> None:
    """Opening a past Conversation must not wait on a pipe, follow a link,
    read without end or fail on what it reads."""
    store, kept = sent_copy(tmp_path)
    store.sent("ses_1", "msg_2", (kept,))
    odd_record(tmp_path, make, kept)

    sent = store.sent_in("ses_1")

    assert not sent.get("msg_1")
    assert [each.id for each in sent["msg_2"]] == [kept.id]


def test_a_tools_picture_is_kept_in_its_conversations_folder(tmp_path: Path) -> None:
    """Card 9: deleting the Conversation removes it with the rest."""
    store = AttachmentFiles(RealFileSystem(), tmp_path)
    picture = ToolPicture("image/png", "shot.png", b"\x89PNG\r\n\x1a\n picture")

    kept = store.keep_shown("ses_1", "call_r34d", 0, picture)

    assert kept is not None
    assert kept.path == tmp_path / ATTACHMENTS / "sessions/ses_1/shown/call_r34d-0"
    assert kept.path.read_bytes() == picture.data
    assert (kept.id, kept.mime, kept.name, kept.size) == (
        "call_r34d-0",
        "image/png",
        "shot.png",
        len(picture.data),
    )
    store.forget("ses_1")
    assert not kept.path.exists()


@pytest.mark.parametrize(("session", "call"), (("..", "call_1"), ("ses_1", "../x")))
def test_a_tools_picture_named_into_another_folder_is_not_kept(
    tmp_path: Path, session: str, call: str
) -> None:
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    picture = ToolPicture("image/png", "shot.png", b"\x89PNG\r\n\x1a\n picture")

    assert store.keep_shown(session, call, 0, picture) is None
    assert not (tmp_path / "x").exists()


def test_a_tools_picture_that_cannot_be_written_is_not_kept(tmp_path: Path) -> None:
    """Review of #200: a failed write, such as a full disk, took the whole
    Engine connection down. A picture is worth less than the answer."""
    store = AttachmentFiles(RealFileSystem(), tmp_path)
    blocked = tmp_path / ATTACHMENTS / "sessions/ses_1/shown"
    blocked.parent.mkdir(parents=True)
    blocked.write_text("a file where the folder goes")
    picture = ToolPicture("image/png", "shot.png", b"\x89PNG\r\n\x1a\n picture")

    assert store.keep_shown("ses_1", "call_1", 0, picture) is None


def test_a_tools_picture_is_not_written_through_a_link(tmp_path: Path) -> None:
    """Review of #200: every other read and write of this store refuses a
    link, so a link planted in the folder must not send the bytes elsewhere."""
    store = AttachmentFiles(RealFileSystem(), tmp_path / "home")
    outside = tmp_path / "notes.txt"
    outside.write_text("mine")
    shown = tmp_path / "home" / ATTACHMENTS / "sessions/ses_1/shown"
    shown.mkdir(parents=True)
    (shown / "call_1-0").symlink_to(outside)
    picture = ToolPicture("image/png", "shot.png", b"\x89PNG\r\n\x1a\n picture")

    assert store.keep_shown("ses_1", "call_1", 0, picture) is None
    assert outside.read_text() == "mine"


def test_a_tools_picture_whose_bytes_are_no_picture_is_not_kept(
    tmp_path: Path,
) -> None:
    """Review of #200: the kind was what the Engine claimed, so a script
    labelled a PNG was kept, and drawn as a picture no longer kept."""
    store = AttachmentFiles(RealFileSystem(), tmp_path)
    script = ToolPicture("image/png", "shot.png", b"#!/bin/sh\necho hi\n")

    assert store.keep_shown("ses_1", "call_1", 0, script) is None


def test_a_tools_picture_larger_than_the_window_draws_is_not_kept(
    tmp_path: Path,
) -> None:
    """Review of #200: nothing held a connector's picture to any size, and
    the window draws none over 64 MiB."""
    store = AttachmentFiles(RealFileSystem(), tmp_path)
    data = b"\x89PNG\r\n\x1a\n" + bytes(64 * 1024 * 1024 - 7)
    huge = ToolPicture("image/png", "huge.png", data)

    assert store.keep_shown("ses_1", "call_1", 0, huge) is None


def test_a_pipe_at_a_tools_pictures_place_does_not_stop_the_engine(
    tmp_path: Path,
) -> None:
    """Review of #200: opening a pipe to write waits for a reader, and the
    Engine's events wait behind it."""
    import threading

    store = AttachmentFiles(RealFileSystem(), tmp_path)
    shown = tmp_path / ATTACHMENTS / "sessions/ses_1/shown"
    shown.mkdir(parents=True)
    os.mkfifo(shown / "call_1-0")
    picture = ToolPicture("image/png", "shot.png", b"\x89PNG\r\n\x1a\n picture")
    kept: list[object] = []
    worker = threading.Thread(
        target=lambda: kept.append(store.keep_shown("ses_1", "call_1", 0, picture)),
        daemon=True,
    )

    worker.start()
    worker.join(timeout=2)
    if worker.is_alive():
        with (shown / "call_1-0").open("rb"):
            pass
    assert kept == [None]


def test_a_tools_picture_is_kept_as_the_kind_its_bytes_are(tmp_path: Path) -> None:
    """Review of #200: written after the code. The Engine's label is not
    trusted; the bytes say what the picture is."""
    store = AttachmentFiles(RealFileSystem(), tmp_path)
    jpeg = ToolPicture("image/png", "photo.png", b"\xff\xd8\xff\xe0 a photo")

    kept = store.keep_shown("ses_1", "call_1", 0, jpeg)

    assert kept is not None and kept.mime == "image/jpeg"
