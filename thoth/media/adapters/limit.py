"""The daily limit a person has chosen for paid pictures.

The usage file is plain text with one line per request, holding its date.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

from osiris.platform import FileSystem

from thoth.media.adapters.limit_setting import daily_limit
from thoth.media.domain.error import MediaError

USAGE_FILE = ".config/osiris/media/images"


class DailyLimit:
    def __init__(
        self,
        files: FileSystem,
        usage: Path,
        today: Callable[[], date],
        *,
        images: int,
    ) -> None:
        self._files = files
        self._usage = usage
        self._today = today
        self._images = images
        #: The day of the last picture taken, for giving it back.
        self._taken: str | None = None

    def take(self) -> None:
        """Count one picture, or refuse it."""
        day = self._today().isoformat()
        if self._used(day) >= self._images:
            raise self._reached()
        self._files.append(self._usage, f"{day}\n")
        self._taken = day
        # Counted again after writing: two servers racing for the last picture
        # may both stop, but can never both spend it.
        if self._used(day) > self._images:
            raise self._reached()

    def give_back(self) -> None:
        """Take back the count of the last picture taken, which was not spent."""
        day, self._taken = self._taken, None
        if day is None:
            return
        lines = self._files.read(self._usage).splitlines()
        if day in lines:
            lines.reverse()
            lines.remove(day)
            lines.reverse()
            self._files.write(self._usage, "".join(f"{line}\n" for line in lines))

    def _reached(self) -> MediaError:
        pictures = "picture" if self._images == 1 else "pictures"
        return MediaError(
            f"Osiris has reached today's limit of {self._images} {pictures}. The "
            "person can change it in Settings, in the Media section of Models."
        )

    def _used(self, day: str) -> int:
        if not self._files.exists(self._usage):
            return 0
        return self._files.read(self._usage).splitlines().count(day)


def todays_limit(
    files: FileSystem, home: Path, today: Callable[[], date]
) -> Callable[[], DailyLimit | None]:
    """The limit the person has chosen, read at each picture; none when they
    chose none."""

    def limit() -> DailyLimit | None:
        images = daily_limit(files, home)
        if images is None:
            return None
        return DailyLimit(files, home / USAGE_FILE, today, images=images)

    return limit
