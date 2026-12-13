from collections.abc import Callable

from gi.repository import Gtk

from thoth.engine import Attachment
from thoth.ui.attachment_tile import AttachmentTile
from thoth.ui.problem_label import ProblemLabel


class ComposerTiles(Gtk.Box):
    """The row of tiles above the text, and why a file could not be added."""

    def __init__(self, on_remove: Callable[[Attachment], None]) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._on_remove = on_remove
        self._row = Gtk.Box(spacing=6)
        self._row.add_css_class("harness-attachment-row")
        self._scroller = Gtk.ScrolledWindow(
            child=self._row,
            vscrollbar_policy=Gtk.PolicyType.NEVER,
            propagate_natural_height=True,
        )
        self._problem = ProblemLabel()
        self.append(self._scroller)
        self.append(self._problem)
        self.set_visible(False)

    def draw(self, attached: tuple[Attachment, ...], problem: str | None) -> None:
        while (child := self._row.get_first_child()) is not None:
            self._row.remove(child)
        for attachment in attached:
            tile = AttachmentTile(attachment)
            tile.remove.connect("clicked", lambda _b, a=attachment: self._on_remove(a))
            self._row.append(tile)
        self._scroller.set_visible(bool(attached))
        self._problem.show_message(problem)
        self.set_visible(bool(attached) or bool(problem))

    def shown(self) -> list[AttachmentTile]:
        tiles = []
        child = self._row.get_first_child()
        while isinstance(child, AttachmentTile):
            tiles.append(child)
            child = child.get_next_sibling()
        return tiles
