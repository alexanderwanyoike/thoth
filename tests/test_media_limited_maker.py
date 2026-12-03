"""The daily limit wraps any image maker, so a new Media provider gets it
with no extra code."""

import pytest

from thoth.media import LimitedMaker, MediaError


class Maker:
    def __init__(self) -> None:
        self.made: list[str] = []

    def make(self, description: str, model: str) -> bytes:
        self.made.append(description)
        return b"picture"


class Limit:
    """One picture a day."""

    def __init__(self) -> None:
        self.taken = 0

    def take(self) -> None:
        if self.taken == 1:
            raise MediaError("Osiris has reached today's limit of 1 picture.")
        self.taken += 1


def test_a_limited_maker_refuses_the_picture_past_the_limit() -> None:
    maker, limit = Maker(), Limit()
    limited = LimitedMaker(maker, lambda: limit.take)

    assert limited.make("A forest", "flux") == b"picture"
    with pytest.raises(MediaError):
        limited.make("A lake", "flux")

    assert maker.made == ["A forest"]


def test_with_no_limit_chosen_every_picture_is_made() -> None:
    maker = Maker()
    limited = LimitedMaker(maker, lambda: None)

    limited.make("A forest", "flux")
    limited.make("A lake", "flux")

    assert maker.made == ["A forest", "A lake"]
