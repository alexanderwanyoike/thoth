from collections.abc import Callable

from thoth.media.domain import NotSpent
from thoth.media.ports import Limit
from thoth.media.ports.image_maker import ImageMaker


class LimitedMaker:
    """Any image maker, held to the daily limit the person chose. ``limit``
    gives the limit at each picture, as the person can change it at any
    time, or nothing when they chose none."""

    def __init__(self, maker: ImageMaker, limit: Callable[[], Limit | None]) -> None:
        self._maker = maker
        self._limit = limit

    def make(self, description: str, model: str) -> bytes:
        limit = self._limit()
        if limit is not None:
            limit.take()
        try:
            return self._maker.make(description, model)
        except NotSpent:
            if limit is not None:
                limit.give_back()
            raise
