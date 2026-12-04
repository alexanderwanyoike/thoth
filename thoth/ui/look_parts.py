"""What the window's look takes from Osiris."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: A Theme's terminal colours, in order.
type Palette = Callable[[Mapping[str, Any]], tuple[str, ...]]


@dataclass(frozen=True)
class LookParts:
    """Given by the composition root, so the window imports no Osiris app."""

    #: Where the user sheet sits among the display's style providers; the
    #: window's look sits above it.
    user_sheet_priority: int
    #: Makes what keeps libadwaita in the light or dark of the Theme the
    #: engine's record names. A factory, as libadwaita has not started when
    #: the root builds this.
    light_or_dark: Callable[[Path, Callable[[str], Mapping[str, Any]]], object]
    palette: Palette
