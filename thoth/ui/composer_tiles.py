from collections.abc import Callable

from gi.repository import Gtk

from thoth.engine import Attachment
from thoth.ui.attachment_tile import SIDE, AttachmentTile
from thoth.ui.problem_label import ProblemLabel


class ComposerTiles(Gtk.Box):
    """The row of tiles above the text, and why a file could not be added."""

    def __init__(self, on_remove: Callable[[Attachment], None]) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._on_remove = on_remove
        #: The tiles drawn so far, by attachment, so a change reads no picture
        #: again.
        self._drawn: dict[str, AttachmentTile] = {}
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

    def draw(self, held: tuple[Attachment | str, ...], problem: str | None) -> None:
        """``held`` in the order the files were added: a kept copy, or the name
        of a file the service is still keeping."""
        while (child := self._row.get_first_child()) is not None:
            self._row.remove(child)
        drawn = {}
        for each in held:
            if isinstance(each, str):
                self._row.append(_waiting_tile(each))
            else:
                drawn[each.id] = self._tile(each)
                self._row.append(drawn[each.id])
        self._drawn = drawn
        shown = bool(held)
        self._scroller.set_visible(shown)
        self._problem.show_message(problem)
        self.set_visible(shown or bool(problem))

    def _tile(self, attachment: Attachment) -> AttachmentTile:
        if (drawn := self._drawn.get(attachment.id)) is not None:
            return drawn
        tile = AttachmentTile(attachment)
        tile.remove_button.connect("clicked", lambda _b: self._on_remove(attachment))
        return tile

    def waiting(self) -> list[Gtk.Widget]:
        return [
            child
            for child in _children(self._row)
            if child.has_css_class("harness-attachment-waiting")
        ]

    def shown(self) -> list[AttachmentTile]:
        return [
            child for child in _children(self._row) if isinstance(child, AttachmentTile)
        ]


def _children(box: Gtk.Box) -> list[Gtk.Widget]:
    children = []
    child = box.get_first_child()
    while child is not None:
        children.append(child)
        child = child.get_next_sibling()
    return children


def _waiting_tile(name: str) -> Gtk.Widget:
    """A file the service is still keeping; Send waits for it."""
    tile = Gtk.Box(tooltip_text=name, halign=Gtk.Align.CENTER)
    tile.add_css_class("harness-attachment-tile")
    tile.add_css_class("harness-attachment-waiting")
    tile.set_size_request(SIDE, SIDE)
    tile.append(Gtk.Spinner(spinning=True, hexpand=True, halign=Gtk.Align.CENTER))
    return tile
