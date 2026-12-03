from collections.abc import Callable

from thoth.media.maker import ImageMaker


class LimitedMaker:
    """Any image maker, held to the daily limit the person chose. ``limit``
    gives the limit's counter at each picture, as the person can change it at
    any time, or nothing when they chose none."""

    def __init__(
        self, maker: ImageMaker, limit: Callable[[], Callable[[], None] | None]
    ) -> None:
        self._maker = maker
        self._limit = limit

    def make(self, description: str, model: str) -> bytes:
        take = self._limit()
        if take is not None:
            take()
        return self._maker.make(description, model)
