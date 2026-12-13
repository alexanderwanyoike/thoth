"""One selection across the widgets of a rendered answer."""

from collections.abc import Iterator

from gi.repository import Gdk, Graphene, Gtk, Pango

from thoth.ui.code_view import CodeView

type Text = Gtk.Label | Gtk.TextView
type Position = tuple[int, int]


def _table(grid: Gtk.Grid) -> Iterator[tuple[Text, str]]:
    for cell in grid:
        column, row, _, _ = grid.query_child(cell)
        separator = "\n" if row else "\n\n"
        yield cell, "\t" if column else separator


def _parts(block: Gtk.Widget) -> Iterator[tuple[Text, str]]:
    """Text in reading order and the separator before each piece."""
    if isinstance(block, Gtk.Label):
        yield block, "\n\n"
    elif isinstance(block, CodeView):
        yield block.view, "\n\n"
    elif isinstance(block, Gtk.Grid):
        yield from _table(block)
    elif block.has_css_class("harness-list"):
        for index, row in enumerate(block):
            marker, item = row
            yield marker, "\n" if index else "\n\n"
            yield item, " "


def _ends_row(widget: Text) -> bool:
    parent = widget.get_parent()
    if isinstance(parent, Gtk.Grid):
        column, row, width, _ = parent.query_child(widget)
        return parent.get_child_at(column + width, row) is None
    return not widget.has_css_class("harness-list-marker")


def _text(widget: Text) -> str:
    if isinstance(widget, Gtk.Label):
        return widget.get_text()
    buffer = widget.get_buffer()
    return buffer.get_text(*buffer.get_bounds(), False).removesuffix("\n")


def _offset(widget: Text, x: float, y: float) -> int:
    if isinstance(widget, Gtk.TextView):
        point = widget.window_to_buffer_coords(
            Gtk.TextWindowType.WIDGET, int(x), int(y)
        )
        _, it, trailing = widget.get_iter_at_position(*point)
        return it.get_offset() + trailing
    left, top = widget.get_layout_offsets()
    _, byte, trailing = widget.get_layout().xy_to_index(
        int((x - left) * Pango.SCALE), int((y - top) * Pango.SCALE)
    )
    return len(widget.get_text().encode()[:byte].decode()) + trailing


def _highlight(widget: Text, start: int, end: int) -> None:
    # Native selections compete for the primary clipboard, even within one answer.
    color = widget.get_color()
    color.alpha = 0.3
    if isinstance(widget, Gtk.TextView):
        buffer = widget.get_buffer()
        tag = buffer.get_tag_table().lookup("answer-selection")
        if not tag:
            tag = buffer.create_tag("answer-selection", background_rgba=color)
        buffer.remove_tag(tag, *buffer.get_bounds())
        if start < end:
            buffer.apply_tag(
                tag, buffer.get_iter_at_offset(start), buffer.get_iter_at_offset(end)
            )
        return
    attrs = Pango.AttrList()
    if start < end:
        text = widget.get_text()
        background = Pango.attr_background_new(
            int(color.red * 65535), int(color.green * 65535), int(color.blue * 65535)
        )
        for attr in (
            background,
            Pango.attr_background_alpha_new(int(color.alpha * 65535)),
        ):
            attr.start_index = len(text[:start].encode())
            attr.end_index = len(text[:end].encode())
            attrs.insert(attr)
    widget.set_attributes(attrs)


class AnswerSelection:
    def __init__(self, answer: Gtk.Box):
        self._parts: list[tuple[Text, str]] = []
        self._anchor: Position | None = None
        self._ranges: dict[Text, tuple[int, int]] = {}
        self._selected = ""
        press = Gtk.GestureClick()
        press.set_button(Gdk.BUTTON_PRIMARY)
        press.connect("pressed", self._press)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._motion)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", lambda _: self._clear())
        for controller in (press, motion, keys, focus):
            controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            answer.add_controller(controller)

    def refresh(self, answer: Gtk.Box) -> None:
        if self._anchor is None:
            return
        source = self._parts[self._anchor[0]][0]
        if not source.is_ancestor(answer) or any(
            not widget.is_ancestor(answer) for widget in self._ranges
        ):
            self._clear()
        else:
            self._parts = [part for block in answer for part in _parts(block)]

    def _clear(self) -> None:
        for widget in self._ranges:
            _highlight(widget, 0, 0)
        self._ranges.clear()
        self._selected = ""
        self._anchor = None
        self._parts = []

    def _press(self, press: Gtk.GestureClick, _count: int, x: float, y: float) -> None:
        self._clear()
        answer = press.get_widget()
        assert isinstance(answer, Gtk.Box)
        target = answer.pick(x, y, Gtk.PickFlags.DEFAULT)
        if target is None or target.get_ancestor(Gtk.Button) is not None:
            return
        self._parts = [part for block in answer for part in _parts(block)]
        if self._parts:
            self._anchor = self._position(answer, x, y)

    def _position(self, answer: Gtk.Widget, x: float, y: float) -> Position:
        pointer = Graphene.Point().init(x, y)
        for index, (widget, _) in enumerate(self._parts):
            _, point = answer.compute_point(widget, pointer)
            if point.y < 0:
                return index, 0
            if point.y < widget.get_height() and (
                point.x < widget.get_width() or _ends_row(widget)
            ):
                return index, _offset(widget, point.x, point.y)
        return len(self._parts) - 1, len(_text(self._parts[-1][0]))

    def _motion(self, motion: Gtk.EventControllerMotion, x: float, y: float) -> None:
        if (
            self._anchor is None
            or not motion.get_current_event_state() & Gdk.ModifierType.BUTTON1_MASK
        ):
            return
        answer = motion.get_widget()
        assert answer is not None
        cursor = self._position(answer, x, y)
        if not self._ranges:
            if cursor[0] == self._anchor[0]:
                return
            source = self._parts[self._anchor[0]][0]
            source.grab_focus()
            for controller in source.observe_controllers():
                if isinstance(controller, Gtk.GestureDrag):
                    controller.reset()
            if isinstance(source, Gtk.Label):
                source.select_region(0, 0)
            else:
                buffer = source.get_buffer()
                buffer.place_cursor(buffer.get_start_iter())
        self._select(*sorted((self._anchor, cursor)))

    def _select(self, first: Position, last: Position) -> None:
        pieces = []
        ranges = {}
        for index in range(first[0], last[0] + 1):
            widget, separator = self._parts[index]
            text = _text(widget)
            start = first[1] if index == first[0] else 0
            end = last[1] if index == last[0] else len(text)
            ranges[widget] = start, end
            if self._ranges.get(widget) != (start, end):
                _highlight(widget, start, end)
            if index != first[0]:
                pieces.append(separator)
            pieces.append(text[start:end])
        for widget in self._ranges.keys() - ranges.keys():
            _highlight(widget, 0, 0)
        self._ranges = ranges
        self._selected = "".join(pieces)

    def _key(
        self,
        keys: Gtk.EventControllerKey,
        key: int,
        _code: int,
        state: Gdk.ModifierType,
    ) -> bool:
        if (
            not self._selected
            or key != Gdk.KEY_c
            or not state & Gdk.ModifierType.CONTROL_MASK
        ):
            return False
        answer = keys.get_widget()
        assert answer is not None
        answer.get_clipboard().set(self._selected)
        return True
