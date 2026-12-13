"""Copy a range of the rendered answer, not its Markdown source."""

import pytest
from gi.repository import Gdk, Graphene, Gtk, Pango

from thoth.conversations import State, Turn

from .conftest import settle, widgets
from .test_turn_view import STYLE, drawn


def position(answer: Gtk.Box, label: Gtk.Label, prefix: str) -> tuple[float, float]:
    rect = label.get_layout().index_to_pos(len(prefix.encode()))
    x, y = label.get_layout_offsets()
    point = Graphene.Point().init(
        x + rect.x / Pango.SCALE, y + rect.height / Pango.SCALE / 2
    )
    _, at = label.compute_point(answer, point)
    return at.x, at.y


def copy_selection(answer: Gtk.Box) -> bool:
    return any(
        controller.emit("key-pressed", Gdk.KEY_c, 0, Gdk.ModifierType.CONTROL_MASK)
        for controller in answer.observe_controllers()
        if isinstance(controller, Gtk.EventControllerKey)
    )


@pytest.mark.parametrize(
    ("backwards", "row_end"), [(True, False), (False, False), (False, True)]
)
def test_drag_across_blocks_copies_only_the_selected_text(
    backwards: bool, row_end: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    turn = Turn(
        "What should I pack?",
        "## Café kit\n\nPack **water**.\n\n- Tea\n- Milk\n\n"
        "| A | B |\n| - | - |\n| 1 | 2 |\n\n```sh\nls\n```\n\n> Go home",
        State.ANSWERING,
    )
    view = drawn(turn)
    answer = view.answer
    window = Gtk.Window(child=view, default_width=410)
    window.present()
    try:
        labels = [w for w in widgets(answer) if isinstance(w, Gtk.Label)]
        assert settle(lambda: labels[-1].get_height() > 0)
        start = position(answer, labels[0], "Café ")
        end = position(answer, labels[-1], "Go")
        expected = "kit\n\nPack water.\n\n• Tea\n• Milk\n\nA\tB"
        if row_end:
            header = next(label for label in labels if label.get_text() == "B")
            end = answer.get_width() + 10, position(answer, header, "B")[1]
        else:
            expected += "\n1\t2\n\nls\n\nGo"
        if backwards:
            start, end = end, start
        copied: list[str] = []
        clipboard = answer.get_clipboard()
        clipboard.set("unchanged")
        for controller in answer.observe_controllers():
            if isinstance(controller, Gtk.GestureClick):
                controller.emit("pressed", 1, *start)
        for controller in answer.observe_controllers():
            if isinstance(controller, Gtk.EventControllerMotion):
                monkeypatch.setattr(
                    controller,
                    "get_current_event_state",
                    lambda: Gdk.ModifierType.BUTTON1_MASK,
                )
                controller.emit("motion", *start)
                controller.emit("motion", *end)
        turn.answer += "\n\nMore to come."
        view.update(turn, STYLE, None)
        assert copy_selection(answer)
        clipboard.read_text_async(
            None, lambda board, result: copied.append(board.read_text_finish(result))
        )
        assert settle(lambda: bool(copied))
        assert copied == [expected]
        turn.answer = "A replacement."
        view.update(turn, STYLE, None)
        assert not copy_selection(answer)
    finally:
        window.destroy()
