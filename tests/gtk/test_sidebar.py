"""The sidebar of Expanded: past Conversations grouped by Project."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace

from gi.repository import Adw, Gtk
from osiris.platform import FakeFileSystem

from thoth.conversations import HistoryRead, SavedProject, SavedProjects
from thoth.engine import ModelRef, Past
from thoth.status import Status
from thoth.ui.conversation_history import ConversationHistory
from thoth.ui.history_presenter import sidebar_view
from thoth.ui.sidebar import Sidebar
from thoth.ui.sidebar_actions import SidebarActions

from .conftest import texts, widgets

HOME = Path("/home/tester")
TIMER = Past("ses_timer", "Build a pomodoro timer", HOME / "Code" / "pomodoro", 30)
THEME = Past("ses_theme", "Make me a calm theme", HOME, 20)


class Opened:
    def __init__(self) -> None:
        self.sessions: list[str] = []
        self.new = 0
        self.new_project = 0
        self.new_in: list[Path] = []
        self.archived: list[str] = []
        self.deleted: list[tuple[str, str]] = []


def sidebar(
    current: str | None = None,
    statuses: Mapping[str, Status] | None = None,
    pasts: list[Past] | None = None,
    saved: SavedProjects | None = None,
) -> tuple[Sidebar, Opened]:
    opened = Opened()
    widget = Sidebar(
        SidebarActions(
            open_past=opened.sessions.append,
            new=lambda: _new(opened),
            new_project=lambda: _new_project(opened),
            new_in=opened.new_in.append,
            remove_project=print,
            archive=opened.archived.append,
            delete=lambda session, title: opened.deleted.append((session, title)),
            fold=print,
        )
    )
    widget.show_history(
        sidebar_view(
            HistoryRead(
                [TIMER, THEME] if pasts is None else pasts,
                frozenset(),
                saved or SavedProjects(),
            ),
            HOME,
            current=current,
            statuses=statuses or {},
        )
    )
    return widget, opened


def _new(opened: Opened) -> None:
    opened.new += 1


def _new_project(opened: Opened) -> None:
    opened.new_project += 1


def rows(widget: Sidebar) -> list[Gtk.ListBoxRow]:
    return [w for w in widgets(widget) if isinstance(w, Gtk.ListBoxRow)]


def row_with(widget: Sidebar, text: str) -> Gtk.ListBoxRow:
    return next(row for row in rows(widget) if text in texts(row))


def test_catalogue_restores_the_maker_under_a_waiting_badge() -> None:
    from thoth.accounts import ModelInfo
    from thoth.model_menu import KnownModels

    widget, _ = sidebar()
    model = ModelRef("relay", "openai/gpt-6.2-sol")
    past = Past("g", "Known", HOME, 3, model)
    view = sidebar_view(
        HistoryRead([past], frozenset(), SavedProjects()),
        HOME,
        current="g",
        statuses={"g": Status.WAITING},
    )
    widget.show_history(view)
    row = widget.list.get_selected_row()
    assert status(row) is row.get_child().get_first_child()
    widget.show_models(KnownModels((ModelInfo(model, "Sol", family="gpt-6"),)))
    assert widget.list.get_selected_row() is row
    for _ in range(2):
        row = widget.list.get_selected_row()
        mark = row.get_child().get_first_child()
        assert isinstance(mark, Gtk.Overlay)
        assert mark.get_child().get_icon_name() == "osiris-provider-openai-symbolic"
        assert status(mark).has_css_class("waiting")
        assert row.get_tooltip_text() == "Sol, Waiting for you"
        widget.show_history(view)


def test_maker_marks_leave_titles_aligned_even_without_a_known_maker() -> None:
    widget, _ = sidebar()
    known = Past("g", "Known", HOME, 3, ModelRef("relay", "gpt-5"))
    unknown = Past("u", "Unknown", HOME, 2, ModelRef("relay", "other"))
    widget.show_history(
        sidebar_view(
            HistoryRead([known, unknown, THEME], frozenset(), SavedProjects()),
            HOME,
            current=None,
            statuses={},
        )
    )
    for past, icon, tooltip in (
        (known, "osiris-provider-openai-symbolic", "gpt-5"),
        (unknown, None, "other"),
        (THEME, None, None),
    ):
        row = row_with(widget, past.title)
        slot = row.get_child().get_first_child()
        assert slot.measure(Gtk.Orientation.HORIZONTAL, -1).minimum == 16
        images = [w for w in widgets(slot) if isinstance(w, Gtk.Image)]
        assert [image.get_icon_name() for image in images if image.get_icon_name()] == (
            [icon] if icon else []
        )
        assert row.get_tooltip_text() == tooltip


def test_projects_come_first_with_their_conversations_then_the_rest() -> None:
    widget, _ = sidebar()
    shown = texts(widget)
    order = [
        shown.index(t)
        for t in (
            "New conversation",
            "pomodoro",
            "Build a pomodoro timer",
            "Conversations",
            "Make me a calm theme",
        )
    ]
    assert order == sorted(order)


def test_each_group_has_its_own_heading_and_no_extra_projects_row() -> None:
    widget, _ = sidebar()
    assert "Projects" not in texts(widget)
    for name in ("pomodoro", "Conversations"):
        row = row_with(widget, name)
        assert row.has_css_class("harness-sidebar-heading")
        assert any(
            isinstance(w, Gtk.Image) and w.get_icon_name() == "pan-down-symbolic"
            for w in widgets(row)
        )


def test_choosing_a_conversation_opens_it() -> None:
    widget, opened = sidebar()
    widget.list.emit("row-activated", row_with(widget, "Make me a calm theme"))
    assert opened.sessions == ["ses_theme"]


def test_groups_survive_restart_and_opening_a_session_reveals_only_its_group():
    from thoth.ui.sidebar_folds import SidebarFolds

    files = FakeFileSystem()

    def start():
        host = SimpleNamespace(
            folds=SidebarFolds(files, HOME),
            session=TIMER.session,
            home=HOME,
            background=lambda work, done: done(work()),
            window=lambda: widget,
        )
        client = SimpleNamespace(
            load_history=lambda: HistoryRead([TIMER, THEME], frozenset()),
            history_statuses=lambda: {},
        )
        history = ConversationHistory(host, client)
        widget = Sidebar(
            SidebarActions(
                open_past=history.open_past,
                new=print,
                new_project=print,
                new_in=print,
                remove_project=print,
                archive=print,
                delete=print,
                fold=history.toggle,
            )
        )
        history.load()
        return widget, history

    widget, history = start()
    for heading in ("pomodoro", "Conversations"):
        row_with(widget, heading).emit("activate")
    history.load()
    assert TIMER.title not in texts(widget) and THEME.title not in texts(widget)
    widget, history = start()
    assert TIMER.title not in texts(widget) and THEME.title not in texts(widget)
    history.open_past(TIMER.session)
    assert TIMER.title in texts(widget) and THEME.title not in texts(widget)
    selected = widget.list.get_selected_row()
    history.open_past(TIMER.session)
    assert widget.list.get_selected_row() is selected
    row_with(widget, "Conversations").emit("activate")
    assert THEME.title in texts(widget)


def test_folds_still_toggle_on_a_read_only_screen(tmp_path):
    from osiris.platform import RealFileSystem

    from thoth.ui.sidebar_folds import SidebarFolds

    (tmp_path / ".local").touch()
    folds = SidebarFolds(RealFileSystem(), tmp_path)
    folds.toggle(HOME)
    assert HOME in folds.folders
    folds.toggle(HOME)
    assert HOME not in folds.folders


def test_toggling_a_group_reuses_loaded_statuses():
    from thoth.ui.sidebar_folds import SidebarFolds

    views = []
    host = SimpleNamespace(
        session=None,
        home=HOME,
        folds=SidebarFolds(FakeFileSystem(), HOME),
        background=lambda work, done: done(work()),
        window=lambda: SimpleNamespace(show_history=views.append),
    )
    reads = []
    client = SimpleNamespace(
        load_history=lambda: HistoryRead([THEME], frozenset()),
        history_statuses=lambda: reads.append(True) or {THEME.session: Status.WAITING},
    )
    history = ConversationHistory(host, client)
    history.load()
    history.toggle(None)
    history.toggle(None)
    assert views[-1].loose[0].status is Status.WAITING
    assert len(reads) == 1


def test_new_conversation_starts_one() -> None:
    widget, opened = sidebar()
    widget.list.emit("row-activated", row_with(widget, "New conversation"))
    assert opened.new == 1


def test_new_project_asks_for_one() -> None:
    widget, opened = sidebar()
    widget.list.emit("row-activated", row_with(widget, "New project"))
    assert opened.new_project == 1


def test_new_project_is_never_marked_as_the_one_on_screen() -> None:
    widget, _ = sidebar()
    assert not row_with(widget, "New project").get_selectable()


def test_the_conversation_on_screen_is_marked() -> None:
    widget, _ = sidebar(current="ses_timer")
    assert widget.list.get_selected_row() is row_with(widget, "Build a pomodoro timer")


def button(root: Gtk.Widget, tooltip: str) -> Gtk.Button:
    return next(
        w
        for w in widgets(root)
        if isinstance(w, Gtk.Button) and w.get_tooltip_text() == tooltip
    )


def labelled(root: Gtk.Widget, label: str) -> Gtk.Button:
    return next(
        w for w in widgets(root) if isinstance(w, Gtk.Button) and w.get_label() == label
    )


def test_a_conversation_can_be_started_in_a_project() -> None:
    widget, opened = sidebar()
    button(row_with(widget, "pomodoro"), "New conversation in pomodoro").emit("clicked")
    assert opened.new_in == [HOME / "Code" / "pomodoro"]


def test_a_conversation_can_be_archived() -> None:
    widget, opened = sidebar()
    row = row_with(widget, "Make me a calm theme")
    next(
        w
        for w in widgets(row)
        if isinstance(w, Gtk.Button) and w.get_label() == "Archive"
    ).emit("clicked")
    assert opened.archived == ["ses_theme"]


def test_a_conversation_can_be_deleted() -> None:
    widget, opened = sidebar()
    row = row_with(widget, "Make me a calm theme")
    next(
        w
        for w in widgets(row)
        if isinstance(w, Gtk.Button) and w.get_label() == "Delete…"
    ).emit("clicked")
    assert opened.deleted == [("ses_theme", "Make me a calm theme")]


def status(row: Gtk.Widget) -> Gtk.Widget | None:
    return next((w for w in widgets(row) if w.has_css_class("harness-status")), None)


def test_folded_headings_show_a_plain_status_after_the_name_until_reopened() -> None:
    widget, _ = sidebar()
    statuses = {TIMER.session: Status.WAITING, THEME.session: Status.DONE}
    widget.show_history(
        sidebar_view(
            HistoryRead([TIMER, THEME], frozenset(), SavedProjects()),
            HOME,
            current=None,
            statuses=statuses,
            folded={TIMER.directory, HOME},
        )
    )
    for title, state in (("pomodoro", Status.WAITING), ("Conversations", Status.DONE)):
        row = row_with(widget, title)
        mark = status(row)
        assert isinstance(mark, Gtk.Image) and not mark.has_css_class("badge")
        assert mark.get_prev_sibling().get_text() == title
        assert row.get_tooltip_text() == state.value
    widget.show_history(
        sidebar_view(
            HistoryRead([TIMER, THEME], frozenset(), SavedProjects()),
            HOME,
            current=None,
            statuses=statuses,
        )
    )
    assert status(row_with(widget, "pomodoro")) is None
    assert status(row_with(widget, "Conversations")) is None


def test_status_badges_keep_the_model_visible_and_name_both() -> None:
    widget, _ = sidebar()
    past = Past("g", "Known", HOME, 3, ModelRef("relay", "gpt-5"))
    for state in Status:
        widget.show_history(
            sidebar_view(
                HistoryRead([past], frozenset(), SavedProjects()),
                HOME,
                current=None,
                statuses={"g": state},
            )
        )
        row = row_with(widget, past.title)
        mark = row.get_child().get_first_child()
        assert isinstance(mark, Gtk.Overlay)
        assert mark.get_child().get_icon_name() == "osiris-provider-openai-symbolic"
        badge = status(mark)
        assert badge.get_halign() == badge.get_valign() == Gtk.Align.END
        assert badge.measure(Gtk.Orientation.HORIZONTAL, -1).minimum >= 12
        assert row.get_tooltip_text() == f"gpt-5, {state.value}"
        assert Gtk.test_accessible_has_property(row, Gtk.AccessibleProperty.LABEL)


def test_each_conversation_says_how_it_stands() -> None:
    widget, _ = sidebar(
        statuses={"ses_timer": Status.WORKING, "ses_theme": Status.WAITING}
    )
    working = row_with(widget, TIMER.title)
    waiting = row_with(widget, THEME.title)
    spinner = status(working)
    assert isinstance(spinner, Gtk.Image)
    animation = spinner.get_paintable()
    assert isinstance(animation, Adw.SpinnerPaintable)
    assert animation.get_widget() is spinner
    question = status(waiting)
    assert isinstance(question, Gtk.Image)
    assert question.get_icon_name() == "osiris-waiting-symbolic"
    for row, words in ((working, "Working"), (waiting, "Waiting for you")):
        assert words not in texts(row)
        assert row.get_tooltip_text() == words
        assert Gtk.test_accessible_has_property(row, Gtk.AccessibleProperty.LABEL)
        assert row.get_child().get_first_child() is status(row)


def test_a_conversation_done_and_unread_stands_out_until_read() -> None:
    widget, _ = sidebar(statuses={"ses_theme": Status.DONE})
    row = row_with(widget, "Make me a calm theme")
    title = next(w for w in widgets(row) if isinstance(w, Gtk.Label))
    tick = status(row)
    assert isinstance(tick, Gtk.Image)
    assert tick.get_icon_name() == "osiris-done-symbolic"
    assert row.get_tooltip_text() == "Done"
    assert title.has_css_class("harness-unread")
    assert status(row_with(widget, "Build a pomodoro timer")) is None


def test_a_saved_project_with_no_conversation_draws_its_new_conversation_button() -> (
    None
):
    """Review of PR 153: only the presenter was tested for this, and the
    card asks for the drawn line."""
    recipes = HOME / "Code" / "recipes"
    saved = SavedProjects(
        (SavedProject("Recipe book", recipes, "2026-12-12T10:00:00+00:00"),)
    )
    widget, opened = sidebar(pasts=[], saved=saved)

    start = next(
        w
        for w in widgets(widget)
        if isinstance(w, Gtk.Button)
        and w.get_tooltip_text() == "New conversation in Recipe book"
    )
    start.emit("clicked")
    assert opened.new_in == [recipes]
