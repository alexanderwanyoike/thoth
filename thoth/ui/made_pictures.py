from collections.abc import Iterable
from pathlib import Path

from thoth.engine import Attachment

#: The largest a picture a tool made is drawn under its answer (card 8).
MADE_LARGEST = (320, 240)


def made_pictures(paths: Iterable[str | None]) -> tuple[Attachment, ...]:
    """The pictures an answer's changes name, to draw as a question's are."""
    return tuple(
        Attachment(
            path,
            # The picture tools write PNG; the name is no guide to the kind.
            "image/png",
            Path(path).name,
            Path(path),
            0,
        )
        for path in paths
        if path is not None
    )
