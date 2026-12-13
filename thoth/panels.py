"""The Canvas's panels (#194): a group of tabs for each kind of thing it shows,
tiled side by side in the order the groups opened. GTK draws them; this
decides what is open."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Kind(Enum):
    CODE = "code"
    CHANGES = "changes"
    TERMINAL = "terminal"
    BROWSER = "browser"


@dataclass(frozen=True)
class Tab:
    kind: Kind
    #: A file's relative path, a question's message or a generated tab ID.
    key: str
    title: str
    folder: Path | None = None


@dataclass
class Group:
    kind: Kind
    tabs: list[Tab] = field(default_factory=list)
    selected: Tab | None = None


class Panels:
    def __init__(self) -> None:
        self.groups: list[Group] = []

    def stale_files(self, files: Mapping[Path, list[Path]]) -> list[Tab]:
        return [
            tab
            for group in self.groups
            if group.kind is Kind.CODE
            for tab in group.tabs
            if tab.folder is None or Path(tab.key) not in files.get(tab.folder, [])
        ]

    def open(self, tab: Tab) -> None:
        group = next((g for g in self.groups if g.kind is tab.kind), None)
        if group is None:
            group = Group(tab.kind)
            self.groups.append(group)
        if tab not in group.tabs:
            group.tabs.append(tab)
        group.selected = tab

    def close(self, tab: Tab) -> None:
        """The tab before it is selected; a group left empty closes."""
        group = next((g for g in self.groups if tab in g.tabs), None)
        if group is None:
            return
        place = group.tabs.index(tab)
        group.tabs.remove(tab)
        if not group.tabs:
            self.groups.remove(group)
        elif group.selected == tab:
            group.selected = group.tabs[max(place - 1, 0)]
