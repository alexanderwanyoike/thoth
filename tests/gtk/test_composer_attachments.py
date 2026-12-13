"""What the composer holds for the next question: the pictures and videos
added to it, and a word for one that could not be."""

from collections.abc import Callable
from pathlib import Path

from thoth.engine import Attachment
from thoth.ui.composer_attachments import ComposerAttachments

SHOT = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 4)
CLIP = Attachment("a2", "video/mp4", "clip.mp4", Path("/kept/a2"), 9)


def at_once[T](work: Callable[[], T], done: Callable[[T], None]) -> None:
    done(work())


def kept(*attachments: Attachment) -> Callable[[Path, str], Attachment]:
    by_name = {each.name: each for each in attachments}

    def keep(_source: Path, name: str) -> Attachment:
        if name not in by_name:
            raise ValueError("Attach an image or a video")
        return by_name[name]

    return keep


def holding(*attachments: Attachment) -> tuple[ComposerAttachments, list[int]]:
    changes: list[int] = []
    subject = ComposerAttachments(
        kept(*attachments), at_once, lambda: changes.append(1)
    )
    return subject, changes


def test_an_added_picture_is_held_for_the_next_question() -> None:
    subject, changes = holding(SHOT)

    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert subject.attached == (SHOT,)
    assert changes == [1, 1]


def test_a_file_that_cannot_be_added_says_why_and_is_not_held() -> None:
    subject, _ = holding(SHOT)

    subject.add(Path("/home/tester/notes.txt"), "notes.txt")

    assert subject.attached == ()
    assert subject.problem == "notes.txt: Attach an image or a video"


def test_a_file_that_cannot_be_read_says_why() -> None:
    def unreadable(_source: Path, _name: str) -> Attachment:
        raise PermissionError("Permission denied")

    subject = ComposerAttachments(unreadable, at_once, lambda: None)

    subject.add(Path("/root/shot.png"), "shot.png")

    assert subject.problem == "shot.png: Permission denied"


def test_adding_another_clears_the_last_problem() -> None:
    subject, _ = holding(SHOT)
    subject.add(Path("/home/tester/notes.txt"), "notes.txt")

    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert subject.problem is None


def test_a_removed_picture_is_no_longer_held() -> None:
    subject, changes = holding(SHOT, CLIP)
    subject.add(Path("/home/tester/shot.png"), "shot.png")
    subject.add(Path("/home/tester/clip.mp4"), "clip.mp4")

    subject.remove(SHOT)

    assert subject.attached == (CLIP,)
    assert len(changes) == 5


def test_what_is_taken_for_a_question_is_held_no_longer() -> None:
    subject, _ = holding(SHOT)
    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert subject.take() == (SHOT,)
    assert subject.attached == ()


def test_a_pasted_picture_is_removed_once_the_service_has_kept_its_copy(
    tmp_path: Path,
) -> None:
    pasted = tmp_path / "pasted.png"
    pasted.write_bytes(b"png")
    subject, _ = holding(SHOT)

    subject.add_pasted(pasted, "shot.png")

    assert subject.attached == (SHOT,)
    assert not pasted.exists()


def test_a_pasted_picture_is_removed_when_it_cannot_be_kept(tmp_path: Path) -> None:
    pasted = tmp_path / "pasted.png"
    pasted.write_bytes(b"png")
    subject, _ = holding()

    subject.add_pasted(pasted, "shot.png")

    assert subject.problem == "shot.png: Attach an image or a video"
    assert not pasted.exists()


class Later:
    """A background that runs each job only when the test says so."""

    def __init__(self) -> None:
        self.jobs: list[tuple[Callable[[], object], Callable[[object], None]]] = []

    def __call__(self, work, done) -> None:
        self.jobs.append((work, done))

    def finish(self, index: int) -> None:
        work, done = self.jobs[index]
        done(work())


def test_a_picture_still_being_kept_is_waiting_and_not_yet_attached() -> None:
    """Review of #191: Send while a keep ran lost the picture from that
    question and gave it to the next one."""
    later = Later()
    subject = ComposerAttachments(kept(SHOT), later, lambda: None)

    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert subject.waiting == ("shot.png",)
    assert subject.attached == ()
    later.finish(0)
    assert subject.waiting == ()
    assert subject.attached == (SHOT,)


def test_pictures_stay_in_the_order_they_were_added() -> None:
    later = Later()
    subject = ComposerAttachments(kept(SHOT, CLIP), later, lambda: None)
    subject.add(Path("/home/tester/shot.png"), "shot.png")
    subject.add(Path("/home/tester/clip.mp4"), "clip.mp4")

    later.finish(1)
    later.finish(0)

    assert subject.attached == (SHOT, CLIP)


def test_a_file_that_cannot_be_kept_stops_waiting() -> None:
    later = Later()
    subject = ComposerAttachments(kept(), later, lambda: None)
    subject.add(Path("/home/tester/notes.txt"), "notes.txt")

    later.finish(0)

    assert subject.waiting == ()
    assert subject.attached == ()


def test_pictures_go_only_when_osiris_is_not_busy() -> None:
    """Review of #191: a message that waits while Osiris works carries its
    text alone, so its pictures would be lost; they wait in the composer."""
    subject, _ = holding(SHOT)
    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert not subject.ready(busy=True)
    assert subject.problem == "Send pictures and videos once Osiris has answered"
    assert subject.attached == (SHOT,)
    assert subject.ready(busy=False)


def test_a_question_is_not_ready_while_a_file_is_waiting() -> None:
    later = Later()
    subject = ComposerAttachments(kept(SHOT), later, lambda: None)
    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert not subject.ready(busy=False)


def test_text_alone_is_ready_while_osiris_is_busy() -> None:
    subject, _ = holding()

    assert subject.ready(busy=True)


def test_the_last_problem_goes_with_the_question() -> None:
    """Review of #191: a refused file's reason stayed after Send."""
    subject, _ = holding(SHOT)
    subject.add(Path("/home/tester/notes.txt"), "notes.txt")

    subject.take()

    assert subject.problem is None


def test_removing_a_picture_clears_the_last_problem() -> None:
    subject, _ = holding(SHOT)
    subject.add(Path("/home/tester/shot.png"), "shot.png")
    subject.ready(busy=True)

    subject.remove(SHOT)

    assert subject.problem is None


def test_a_file_not_on_this_computer_says_why() -> None:
    """Review of #191: such a file was left out without a word."""
    subject, changes = holding()

    subject.not_here("cat.png")

    assert subject.problem == "cat.png: Attach a file on this computer"
    assert changes == [1]


def test_the_same_file_added_twice_is_held_once() -> None:
    """Review of #191: it went to the model twice."""
    kept_from: list[Path] = []

    def keep(source: Path, _name: str) -> Attachment:
        kept_from.append(source)
        return SHOT

    subject = ComposerAttachments(keep, at_once, lambda: None)

    subject.add(Path("/home/tester/shot.png"), "shot.png")
    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert subject.attached == (SHOT,)
    assert kept_from == [Path("/home/tester/shot.png")]


def test_an_unexpected_error_while_keeping_stops_waiting_and_says_why() -> None:
    """Review of #191: any other error never reached the presenter, so the
    file waited for good and no question could go."""

    def broken(_source: Path, _name: str) -> Attachment:
        raise RuntimeError("Internal error")

    subject = ComposerAttachments(broken, at_once, lambda: None)

    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert subject.waiting == ()
    assert subject.problem == "shot.png: Internal error"
    assert subject.ready(busy=False)


def test_held_lists_every_file_in_the_order_it_was_added() -> None:
    """Review of #191: a file still being kept was drawn after later ones."""
    later = Later()
    subject = ComposerAttachments(kept(SHOT, CLIP), later, lambda: None)
    subject.add(Path("/home/tester/shot.png"), "shot.png")
    subject.add(Path("/home/tester/clip.mp4"), "clip.mp4")

    later.finish(1)

    assert subject.held == ("shot.png", CLIP)


def test_adding_a_file_held_already_clears_the_last_problem_on_screen() -> None:
    subject, changes = holding(SHOT)
    subject.add(Path("/home/tester/shot.png"), "shot.png")
    subject.not_here("cat.png")
    before = len(changes)

    subject.add(Path("/home/tester/shot.png"), "shot.png")

    assert subject.problem is None
    assert len(changes) == before + 1


def test_the_busy_word_goes_once_osiris_has_answered() -> None:
    subject, _ = holding(SHOT)
    subject.add(Path("/home/tester/shot.png"), "shot.png")
    subject.ready(busy=True)

    subject.osiris_is(busy=False)

    assert subject.problem is None


def test_another_problem_stays_when_osiris_answers() -> None:
    subject, _ = holding()
    subject.not_here("cat.png")

    subject.osiris_is(busy=False)

    assert subject.problem == "cat.png: Attach a file on this computer"
