import mimetypes
from collections.abc import Sequence
from pathlib import Path

from thoth.engine import Attachment
from thoth.log import Change

#: The largest a picture a tool made is drawn under its answer (card 8).
MADE_LARGEST = (320, 240)


def made_pictures(changes: Sequence[Change]) -> tuple[Attachment, ...]:
    """The pictures an answer's changes name, to draw as a question's are."""
    return tuple(
        Attachment(
            change.picture,
            mimetypes.guess_type(change.picture)[0] or "image/png",
            Path(change.picture).name,
            Path(change.picture),
            0,
        )
        for change in changes
        if change.picture is not None
    )
