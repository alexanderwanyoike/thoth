"""What the window's look takes from Osiris."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ThemeParts:
    """Given by the composition root, so the window imports no Osiris app.
    ``light_or_dark`` keeps libadwaita in the light or dark of the Theme the
    engine's record names, and ``palette`` gives a Theme's terminal colours.
    ``light_or_dark`` is a factory, not the follower itself, as libadwaita
    has not started when the root builds this."""

    #: Where the user sheet sits among the display's style providers; the
    #: window's look sits above it.
    user_sheet_priority: int
    light_or_dark: Callable[[Path, Callable[[str], Mapping[str, Any]]], object]
    palette: Callable[[Mapping[str, Any]], tuple[str, ...]]
