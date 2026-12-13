from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from thoth.engine import Attachment, AttachmentRefused, Question
from thoth.media import NoStills, Still, VideoStills


def with_stills(
    question: Question,
    as_stills: Callable[[Attachment], bool],
    stills: VideoStills,
    into: Path,
) -> Question:
    """``question`` with each attachment the Engine takes only as stills
    swapped for its stills, and a note for the model that says what they are.
    The stills are saved in ``into``."""
    sent: list[Attachment] = []
    notes = list(question.notes)
    for place, attachment in enumerate(question.attachments):
        if not as_stills(attachment):
            sent.append(attachment)
            continue
        # By place, not id: a question may name one video twice.
        folder = into / str(place)
        folder.mkdir()
        try:
            length, made = stills.stills(attachment.path, folder)
        except NoStills as error:
            raise AttachmentRefused(
                f"Osiris could not take stills from {attachment.name}."
            ) from error
        sent.extend(_as_picture(attachment, n, still) for n, still in enumerate(made))
        notes.append(
            f"{attachment.name} is a video {clock(length)} long. Osiris sent it "
            f"as {len(made)} still{'' if len(made) == 1 else 's'}, "
            f"at {_listed([clock(s.at) for s in made])}."
        )
    return replace(question, attachments=tuple(sent), notes=tuple(notes))


def _as_picture(video: Attachment, n: int, still: Still) -> Attachment:
    return Attachment(
        f"{video.id}-{n + 1}",
        "image/jpeg",
        f"{video.name} at {clock(still.at)}",
        still.path,
        still.path.stat().st_size,
    )


def clock(seconds: float) -> str:
    """m:ss, or h:mm:ss from an hour."""
    hours, rest = divmod(int(seconds), 3600)
    minutes, whole = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{whole:02}" if hours else f"{minutes}:{whole:02}"


def _listed(words: list[str]) -> str:
    if len(words) < 2:
        return "".join(words)
    return f"{', '.join(words[:-1])} and {words[-1]}"
