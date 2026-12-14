"""The drawer window: its top bar and composer, expanding for deep work, and
back."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from gi.repository import Adw, GLib, Gtk

from tests.test_style import OBSIDIAN
from thoth.bootstrap.not_connected import NotConnected
from thoth.conversations import Conversation, SavedProjects
from thoth.engine import Question
from thoth.settings import Models
from thoth.ui.history_presenter import ConversationRow, SidebarView

from .conftest import PNG_1X1, a_program, texts, widgets


class FakeAccountArea:
    def __init__(self) -> None:
        self.backend = NotConnected().accounts
        self.model_settings = Models(None, None)
        self.media = SimpleNamespace(
            connected=lambda: False,
            save_key=lambda _key: None,
            remove_key=lambda: None,
            limit=lambda: None,
            set_limit=lambda _images: None,
        )

    def __getattr__(self, name: str):
        return getattr(self.backend, name)

    def settings(self) -> Models:
        return self.model_settings

    def choose_model(self, _session, model) -> Models:
        self.model_settings = Models(model, self.model_settings.fallback)
        return self.model_settings


class FakeApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id="dev.osiris.HarnessTest")
        self.conversation = Conversation()
        self.home = Path("/home/tester")
        self.client = SimpleNamespace(accounts=FakeAccountArea())
        self.connector_jobs = SimpleNamespace(
            read=lambda: [], save=lambda _c: True, remove=lambda _n: True
        )
        self.skill_jobs = SimpleNamespace(
            choice=lambda _skill: "on", choose=lambda _skill, _choice: True
        )
        self.in_auto_mode = False
        self.service_reached = True

        class Look:
            style = None
            scheme = None
            # A real look always holds the Theme it loaded.
            theme = OBSIDIAN

        self.look = Look()
        # As the real history holds before its first read.
        self.history = SimpleNamespace(projects=SavedProjects())
        self.asked: list[str] = []
        self.new_conversations = 0
        self.opened: list[str] = []
        self.unqueued: list[str] = []
        self.stopped = 0
        self.gone_back: list[object] = []
        self.shown_changes: list[object] = []
        self.sent_now: list[str] = []
        self.offers: dict[str, list[object]] = {"@": [], "/": []}
        self.referenced: list[tuple[object, ...]] = []
        #: The pictures and videos each question took, in order.
        self.attached: list[tuple[object, ...]] = []
        self.offers_fetched = 0
        self.panel_updates = 0
        # The Settings tabs and the proposal cards read this fake directly.
        self.settings_data = self
        self.proposal_cards = SimpleNamespace(card=self.proposal_card)

    @property
    def skill_jobs(self):
        return self.client.skills

    @skill_jobs.setter
    def skill_jobs(self, client) -> None:
        self.client.skills = client

    @property
    def connector_jobs(self):
        return self.client.connectors

    @connector_jobs.setter
    def connector_jobs(self, client) -> None:
        self.client.connectors = client

    @property
    def accounts(self):
        return self.client.accounts

    @accounts.setter
    def accounts(self, backend) -> None:
        self.client.accounts.backend = backend

    @property
    def models(self) -> Models:
        return self.client.accounts.settings()

    @models.setter
    def models(self, settings: Models) -> None:
        self.client.accounts.model_settings = settings

    @property
    def media_settings(self):
        return self.client.accounts.media

    def choose_model(self, model) -> None:
        self.client.accounts.choose_model(self.conversation.session, model)

    def background(self, work, done) -> None:
        done(work())

    def keep_attachment(self, source, name: str) -> object:
        """The service keeps a copy; here the file stands for its copy."""
        from thoth.engine import Attachment

        if not name.endswith((".png", ".mp4")):
            raise ValueError("Attach an image or a video")
        mime = "image/png" if name.endswith(".png") else "video/mp4"
        return Attachment(f"id-{name}", mime, name, source, 4)

    def open_past(self, session: str) -> None:
        self.opened.append(session)

    def ask(self, question: Question) -> None:
        self.asked.append(question.text)
        self.referenced.append(question.references)
        self.attached.append(question.attachments)
        self.conversation.asked(question.text)

    def offered(self, sign: str) -> list[object]:
        return self.offers[sign]

    def refresh_offers(self) -> None:
        self.offers_fetched += 1

    def connector_states(self) -> dict[str, object]:
        return {}

    def read_skills(self) -> list[object]:
        return []

    def skill_origin(self, _path: str) -> str:
        return "Yours"

    def read_saved_rules(self) -> list[object]:
        return []

    def remove_saved_rule(self, _rule: object) -> None:
        pass

    def proposal_card(self, _proposal: object) -> object:
        from gi.repository import Gtk

        return Gtk.Box()

    def update_panel(self) -> None:
        self.panel_updates += 1

    @property
    def question_changes(self) -> object:
        return SimpleNamespace(
            ask_to_go_back=lambda turn, _again=False: self.gone_back.append(turn),
            show_changes=self.shown_changes.append,
            show_all_changes=lambda: None,
        )

    def send_now(self, question: Question) -> None:
        self.sent_now.append(question.text)
        self.referenced.append(question.references)

    @property
    def program_cards(self) -> object:
        from gi.repository import Gtk

        return SimpleNamespace(card=lambda name: Gtk.Label(label=name))

    @property
    def admin_cards(self) -> object:
        from gi.repository import Gtk

        return SimpleNamespace(
            card=lambda _request, **_: Gtk.Box(), focus=self.admin_focus
        )

    def admin_focus(self, _session: str | None) -> bool:
        return False

    @property
    def permission_cards(self) -> object:
        from gi.repository import Gtk

        return SimpleNamespace(
            approval_card=lambda _turn: Gtk.Label(label="approval card"),
            form_card=lambda _turn: Gtk.Label(label="form card"),
        )

    def stop(self) -> None:
        self.stopped += 1

    def unqueue(self, message: str) -> str:
        self.unqueued.append(message)
        return self.conversation.unqueued(message)

    def new_conversation(self, folder: Path | None = None) -> None:
        self.new_conversations += 1
        self.conversation = Conversation()

    def footer_line(self) -> str:
        return ""


def drawer():
    from thoth.ui.drawer import Drawer

    window = Drawer(FakeApp())
    calls: list[str] = []
    window.maximize = lambda: calls.append("maximize")
    window.unmaximize = lambda: calls.append("unmaximize")
    return window, calls


def resized(window, width: int) -> None:
    """``window`` at ``width``, laid out; failing if it never gets there, as
    a test of the narrow drawer is then not one."""
    import time

    from tests.gtk.test_composer_picker import settle

    window.set_default_size(width, 800)
    window.present()
    deadline = time.monotonic() + 5
    while window.get_width() != width and time.monotonic() < deadline:
        GLib.MainContext.default().iteration(False)
    settle()
    assert window.get_width() == width


def test_an_earlier_answer_can_be_redrawn_on_its_own() -> None:
    window, _ = drawer()
    first = window.app.conversation.asked("one")
    window.app.conversation.asked("two")
    window.refresh()
    first.note = "This answer cannot be undone."
    window.redraw(first)
    assert "This answer cannot be undone." in texts(window)


def test_an_answers_picture_is_found_in_its_conversations_folder(tmp_path) -> None:
    window, _ = drawer()
    (tmp_path / "shot.png").write_bytes(PNG_1X1)
    window.app.conversation = Conversation(session="ses_1", folder=tmp_path)
    window.app.conversation.asked("show me").answer = "![the shot](shot.png)"
    window.refresh()

    assert [w for w in widgets(window) if isinstance(w, Gtk.Picture)]
    assert not [t for t in texts(window) if t.startswith("Picture not found")]


def test_an_answers_web_picture_is_fetched_by_the_service(tmp_path) -> None:
    window, _ = drawer()
    (tmp_path / "kept").write_bytes(PNG_1X1)
    asked: list[str] = []
    window.app.client.embeds = SimpleNamespace(
        allowed=lambda site: True,
        fetched=lambda address: asked.append(address) or tmp_path / "kept",
    )
    window.app.conversation = Conversation(session="ses_1", folder=tmp_path)
    window.app.conversation.asked("show me").answer = "![a](https://e.test/a.png)"
    window.refresh()

    assert asked == ["https://e.test/a.png"]
    assert [w for w in widgets(window) if isinstance(w, Gtk.Picture)]


def test_a_web_picture_the_service_refused_says_why(tmp_path) -> None:
    window, _ = drawer()

    def refused(address):
        raise ValueError("Show pictures on the box")

    window.app.client.embeds = SimpleNamespace(
        allowed=lambda site: True, fetched=refused
    )
    window.app.conversation = Conversation(session="ses_1", folder=tmp_path)
    window.app.conversation.asked("show me").answer = "![a](https://e.test/a.png)"
    window.refresh()

    assert (
        "Picture could not be downloaded: https://e.test/a.png "
        "(Show pictures on the box)"
    ) in texts(window)


def test_a_web_picture_shows_once_its_site_is_allowed(tmp_path) -> None:
    window, _ = drawer()
    (tmp_path / "kept").write_bytes(PNG_1X1)
    sites: set[str] = set()
    window.app.client.embeds = SimpleNamespace(
        allowed=lambda site: site in sites,
        allow=sites.add,
        fetched=lambda address: tmp_path / "kept",
    )
    window.app.conversation = Conversation(session="ses_1", folder=tmp_path)
    window.app.conversation.asked("show me").answer = "![a](https://e.test/a.png)"
    window.refresh()
    assert not [w for w in widgets(window) if isinstance(w, Gtk.Picture)]

    show = next(
        w
        for w in widgets(window)
        if isinstance(w, Gtk.Button) and w.get_label() == "Show"
    )
    show.emit("clicked")

    assert sites == {"e.test"}
    assert [w for w in widgets(window) if isinstance(w, Gtk.Picture)]


def test_summoned_on_a_password_card_the_keys_go_to_the_card() -> None:
    """Typed into the composer, the password would be sent to the model."""
    window, _ = drawer()
    window.app.conversation.session = "ses_1"
    focused: list[str | None] = []
    window.app.admin_focus = lambda session: focused.append(session) or True
    window.summon()
    assert focused == ["ses_1"]
    assert not window.entry.has_focus()


def test_the_expand_button_asks_to_fill_the_screen_and_to_come_back() -> None:
    """Expanding goes through the extension, which keeps the drawer at the
    right edge and maximises it; without the extension the app maximises."""
    window, _ = drawer()
    asked: list[bool] = []
    window.app.expand = asked.append
    window.expand_button.emit("clicked")
    window.expand_button.emit("clicked")
    assert asked == [True, False]


def test_the_expand_button_points_the_way_the_drawer_will_go() -> None:
    """The drawer sits at the right edge: it widens to the left and comes
    back to the right."""
    window, _ = drawer()
    window.app.expand = lambda _expanded: None
    assert window.expand_button.get_icon_name() == "xsi-go-previous-symbolic"
    window.expand_button.emit("clicked")
    assert window.expand_button.get_icon_name() == "xsi-go-next-symbolic"
    window.expand_button.emit("clicked")
    assert window.expand_button.get_icon_name() == "xsi-go-previous-symbolic"


def test_the_left_edge_is_a_handle_for_resizing_the_drawer() -> None:
    window, _ = drawer()
    handle = window.resize_handle
    assert handle.get_cursor() is not None
    assert handle.get_cursor().get_name() == "ew-resize"
    assert window.get_child().get_first_child() is handle


class FakeGesture:
    def get_current_event_device(self) -> None:
        return None

    def get_current_button(self) -> int:
        return 1

    def get_current_event_time(self) -> int:
        return 42


def test_pressing_the_handle_asks_the_window_manager_to_resize_from_the_west() -> None:
    from gi.repository import Gdk

    window, _ = drawer()
    window.present()
    calls: list[tuple[object, ...]] = []
    surface = window.get_surface()
    surface.begin_resize = lambda *args: calls.append(args)
    window.resize_handle._pressed(FakeGesture(), 1, 4.0, 100.0)
    assert len(calls) == 1
    edge, _device, button, x, y, time = calls[0]
    assert edge == Gdk.SurfaceEdge.WEST
    assert (button, time) == (1, 42)
    assert (x, y) == (4.0, 100.0)


def test_the_conversation_keeps_a_readable_width_when_the_drawer_is_expanded() -> None:
    from tests.gtk.conftest import widgets

    window, _ = drawer()
    clamps = [w for w in widgets(window) if isinstance(w, Adw.Clamp)]
    assert clamps, "the conversation and composer sit in a clamp"
    assert all(600 <= c.get_maximum_size() <= 900 for c in clamps)


def test_the_providers_page_opens_with_a_back_button_carrying_an_arrow() -> None:
    from tests.gtk.conftest import now, widgets
    from tests.gtk.test_providers_page import FakeAccounts

    window, _ = drawer()
    app = window.app
    app.accounts = FakeAccounts()
    app.background = now
    app.open_page = lambda _url: None
    app.choose_model = lambda _model: None
    app.set_auto_mode = lambda _on: None
    window.show_providers()
    backs = [w for w in widgets(window) if isinstance(w, Adw.ButtonContent)]
    assert [(b.get_label(), b.get_icon_name()) for b in backs] == [
        ("Back", "go-previous-symbolic")
    ]


def test_the_top_bar_starts_a_new_conversation() -> None:
    from gi.repository import Gtk

    from tests.gtk.conftest import widgets

    window, _ = drawer()
    (new,) = [
        w
        for w in widgets(window)
        if isinstance(w, Gtk.Button) and w.get_tooltip_text() == "New conversation"
    ]
    new.emit("clicked")
    assert window.app.new_conversations == 1


def test_the_top_bar_names_the_conversation() -> None:
    window, _ = drawer()
    assert window.title.get_text() == "New conversation"
    window.app.conversation.asked("Make me a calm theme")
    window.refresh()
    assert window.title.get_text() == "Make me a calm theme"


def test_a_held_action_is_drawn_with_the_apps_approval_card() -> None:
    from thoth.activity import Step
    from thoth.engine import Action

    window, _ = drawer()
    turn = window.app.conversation.asked("list /etc")
    turn.held = Step(Action.COMMAND, ("ls /etc",))
    window.refresh()
    assert "approval card" in texts(window)


def test_what_the_model_asks_is_drawn_with_the_apps_form_card() -> None:
    from thoth.engine import FormAsked, FormField

    window, _ = drawer()
    turn = window.app.conversation.asked("make it lavender at dusk")
    turn.form = FormAsked("ses_1", "frm_1", (FormField("q0", "Mood", "Which?"),))
    window.refresh()
    assert "form card" in texts(window)


def test_enter_sends_even_while_osiris_is_busy() -> None:
    from gi.repository import Gdk

    window, _ = drawer()
    window.app.conversation.asked("count to sixty")
    window.refresh()
    window.entry.get_buffer().set_text("stop at ten")
    window.composer._composer_key(None, Gdk.KEY_Return, 0, Gdk.ModifierType(0))
    assert window.app.asked == ["stop at ten"]


def waiting_drawer():
    window, _ = drawer()
    window.app.conversation.asked("count to sixty")
    window.app.conversation.queued("msg_2", "stop at ten")
    window.refresh()
    return window


def button(window: object, label: str) -> object:
    from gi.repository import Gtk

    return next(
        w
        for w in widgets(window)
        if isinstance(w, Gtk.Button) and w.get_label() == label
    )


def test_a_waiting_message_is_shown_and_can_be_removed() -> None:
    window = waiting_drawer()
    assert "stop at ten" in texts(window)
    button(window, "Remove").emit("clicked")
    assert window.app.unqueued == ["msg_2"]
    assert "stop at ten" not in texts(window)


def test_editing_a_waiting_message_puts_it_back_in_the_composer() -> None:
    window = waiting_drawer()
    button(window, "Edit").emit("clicked")
    buffer = window.entry.get_buffer()
    text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
    assert text == "stop at ten"
    assert window.app.unqueued == ["msg_2"]


def test_stop_keeps_waiting_messages_in_the_composer_and_sends_none() -> None:
    window = waiting_drawer()
    window.composer.send.emit("clicked")
    buffer = window.entry.get_buffer()
    text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
    assert (window.app.stopped, window.app.unqueued) == (1, ["msg_2"])
    assert text == "stop at ten"


def test_the_answer_a_delivered_message_steered_stops_working() -> None:
    from thoth.engine import Delivered

    window = waiting_drawer()
    assert window.transcript.views[0].working.ticking
    window.app.conversation.apply(Delivered("ses_1", "msg_2"))
    window.refresh()
    assert not window.transcript.views[0].working.ticking


def test_the_composer_takes_more_than_one_line_and_sends_it() -> None:
    from gi.repository import Gtk

    window, _ = drawer()
    assert isinstance(window.entry, Gtk.TextView)
    window.entry.get_buffer().set_text("first line\nsecond line")
    window.composer.send.emit("clicked")
    assert window.app.asked == ["first line\nsecond line"]
    assert window.entry.get_buffer().get_char_count() == 0


def test_the_model_in_play_is_a_menu_in_the_composer() -> None:
    from gi.repository import Gtk

    from tests.gtk.conftest import texts, widgets

    window, _ = drawer()
    window.refresh()
    menus = [w for w in widgets(window) if isinstance(w, Gtk.MenuButton)]
    assert any("Default model" in texts(m) for m in menus)


def test_the_sidebar_is_beside_the_conversation_and_has_a_toggle() -> None:
    from gi.repository import Gtk

    from tests.gtk.conftest import widgets

    window, _ = drawer()
    assert isinstance(window.split, Adw.OverlaySplitView)
    (toggle,) = [
        w
        for w in widgets(window)
        if isinstance(w, Gtk.ToggleButton) and w.get_tooltip_text() == "Conversations"
    ]
    toggle.set_active(True)
    assert window.split.get_show_sidebar()


def sidebar_row(window, title: str):
    from gi.repository import Gtk

    from tests.gtk.conftest import texts, widgets

    return next(
        w
        for w in widgets(window.sidebar.list)
        if isinstance(w, Gtk.ListBoxRow) and title in texts(w)
    )


def test_choosing_a_past_conversation_in_the_sidebar_opens_it() -> None:
    from pathlib import Path

    from thoth.engine import Past

    window, _ = drawer()
    past = Past("ses_theme", "Make me a calm theme", Path("/home/tester"), 1.0)
    window.show_history(SidebarView((), (ConversationRow(past.session, past.title),)))
    window.sidebar.list.emit("row-activated", sidebar_row(window, past.title))
    assert window.app.opened == ["ses_theme"]


def test_new_project_in_the_sidebar_asks_the_application_for_one() -> None:
    window, _ = drawer()
    asked: list[str] = []
    window.app.history = SimpleNamespace(
        ask_to_create_project=lambda: asked.append("new project")
    )

    window.sidebar.list.emit("row-activated", sidebar_row(window, "New project"))

    assert asked == ["new project"]


class ProjectsKept:
    """Keeps the person's Projects as the service does, over past
    Conversations that never change."""

    def __init__(self, pasts: list[object], saved: object) -> None:
        self.pasts = pasts
        self.saved = saved
        self.removed: list[str] = []

    def load_history(self) -> object:
        from thoth.conversations import HistoryRead

        return HistoryRead(self.pasts, frozenset(), self.saved)

    def history_statuses(self) -> dict[str, object]:
        return {}

    def remove_project(self, folder: str) -> None:
        from pathlib import Path

        self.removed.append(folder)
        self.saved = self.saved.removed(Path(folder))


def test_remove_from_sidebar_hides_a_project_and_its_conversations() -> None:
    from pathlib import Path

    from gi.repository import Gtk

    from thoth.conversations import SavedProject, SavedProjects
    from thoth.engine import Past
    from thoth.ui.conversation_history import ConversationHistory

    from .conftest import now

    home = Path("/home/tester")
    timer = home / "Code" / "timer"
    window, _ = drawer()
    client = ProjectsKept(
        [Past("ses_tick", "Make it tick", timer, 1.0)],
        SavedProjects((SavedProject("Timer", timer, "2026-12-12T10:00:00+00:00"),)),
    )
    window.app.history = ConversationHistory(
        SimpleNamespace(
            window=lambda: window,
            home=home,
            session=None,
            background=now,
            load_history=lambda: window.app.history.load(),
            folds=SimpleNamespace(folders=frozenset()),
        ),
        client,
    )
    window.app.history.load()

    next(
        w
        for w in widgets(sidebar_row(window, "Timer"))
        if isinstance(w, Gtk.Button) and w.get_label() == "Remove from sidebar"
    ).emit("clicked")

    assert client.removed == [str(timer)]
    assert "Timer" not in texts(window.sidebar.list)
    assert "Make it tick" not in texts(window.sidebar.list)


def test_the_canvas_opens_when_there_is_something_to_show_and_folds_the_sidebar() -> (
    None
):
    from pathlib import Path

    window, _ = drawer()
    assert not window.canvas_toggle.get_sensitive()
    window.show_canvas([(a_program(source=Path("/nonexistent")), [])])
    assert window.canvas_toggle.get_sensitive()
    assert window.canvas_toggle.get_active()
    assert window.canvas.get_visible()
    assert not window.split.get_show_sidebar()
    window.canvas_toggle.set_active(False)
    assert not window.canvas.get_visible()
    assert window.split.get_show_sidebar()


def test_the_canvas_draws_code_in_the_themes_colours_from_the_start(
    tmp_path,
) -> None:
    from pathlib import Path

    from gi.repository import GtkSource

    scheme = GtkSource.StyleSchemeManager.get_default().get_scheme("Adwaita-dark")
    (tmp_path / "main.py").write_text("print('tick')\n")
    from thoth.ui.drawer import Drawer

    app = FakeApp()
    app.look.scheme = scheme
    window = Drawer(app)
    window.show_canvas([(a_program(source=tmp_path), [Path("main.py")])])
    assert window.canvas.current_view().get_buffer().get_style_scheme() is scheme


def test_in_a_narrow_drawer_the_conversation_list_slides_over_the_conversation() -> (
    None
):
    from gi.repository import GLib

    window, _ = drawer()
    window.set_default_size(440, 800)
    window.present()
    context = GLib.MainContext.default()
    for _ in range(200):
        context.iteration(False)
        if window.get_width() == 440:
            break
    for _ in range(50):
        context.iteration(False)
    window.sidebar_toggle.set_active(True)
    assert window.split.get_collapsed()
    assert not window.canvas_toggle.get_visible()


def test_in_a_narrow_drawer_choosing_a_conversation_folds_the_list_away() -> None:
    from pathlib import Path

    from gi.repository import GLib

    from thoth.engine import Past

    window, _ = drawer()
    window.set_default_size(440, 800)
    window.present()
    context = GLib.MainContext.default()
    for _ in range(250):
        context.iteration(False)
    past = Past("ses_theme", "Make me a calm theme", Path("/home/tester"), 1.0)
    window.show_history(SidebarView((), (ConversationRow(past.session, past.title),)))
    window.sidebar_toggle.set_active(True)
    window.sidebar.list.emit("row-activated", sidebar_row(window, past.title))
    assert window.app.opened == ["ses_theme"]
    assert not window.split.get_show_sidebar()


def test_a_draft_never_replaces_what_the_person_typed() -> None:
    window, _ = drawer()
    buffer = window.entry.get_buffer()
    buffer.set_text("half a thought")
    window.draft("Convert this theme")
    text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
    assert "half a thought" in text
    assert "Convert this theme" in text


def test_a_draft_fills_an_empty_input() -> None:
    window, _ = drawer()
    window.draft("Convert this theme")
    buffer = window.entry.get_buffer()
    text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
    assert text == "Convert this theme"


def test_while_osiris_works_a_message_can_be_sent_now() -> None:
    """It stops what Osiris is doing and is taken next (#188)."""
    window, _ = drawer()
    window.app.conversation.asked("count to sixty")
    window.refresh()
    assert window.composer.send_now.get_visible()
    assert "stop" in window.composer.send_now.get_tooltip_text().lower()
    window.entry.get_buffer().set_text("stop, count to ten")
    window.composer.send_now.emit("clicked")
    buffer = window.entry.get_buffer()
    assert window.app.sent_now == ["stop, count to ten"]
    assert buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False) == ""


def test_with_nothing_working_there_is_nothing_to_cut_into() -> None:
    window, _ = drawer()
    window.refresh()
    assert not window.composer.send_now.get_visible()


def test_a_canvas_opened_in_a_narrow_drawer_is_shown_once_it_is_wide() -> None:
    """The narrow drawer hides the Canvas; widening it must bring it back."""
    from pathlib import Path

    window, _ = drawer()
    resized(window, 440)
    window.show_canvas([(a_program(source=Path("/nonexistent")), [])])
    resized(window, 1600)
    assert window.canvas_toggle.get_visible()
    assert window.canvas_toggle.get_active()
    assert window.canvas.get_visible()


def test_a_canvas_squeezed_by_the_narrow_drawer_has_room_once_it_is_wide() -> None:
    """A Program card wider than the narrow drawer once pushed the Canvas to
    no width at all, and widening kept it there, so the Canvas was open with
    no way back."""
    from pathlib import Path

    from thoth.conversations import State
    from thoth.log import Change

    window, _ = drawer()
    turn = window.app.conversation.asked("make a notes app")
    turn.end(State.DONE)
    wider_than_the_drawer = "notes-that-keep-what-you-write-and-read-it-back-later"
    turn.changes.append(
        Change(
            f"{wider_than_the_drawer}: change",
            {"action": "revert_commit", "name": wider_than_the_drawer, "commit": "a"},
            wider_than_the_drawer,
        )
    )
    window.refresh()
    resized(window, 1920)
    window.show_canvas([(a_program(source=Path("/nonexistent")), [])])
    resized(window, 440)
    resized(window, 1920)
    least, _natural, _baseline, _natural_baseline = window.canvas.measure(
        Gtk.Orientation.HORIZONTAL, -1
    )
    assert window.canvas.get_mapped()
    assert window.canvas.get_width() >= least


def test_tool_pictures_wrap_when_the_canvas_is_widened(tmp_path: Path) -> None:
    from tests.gtk.test_composer_picker import settle
    from tests.gtk.test_question_pictures import picture, pictures
    from thoth.activity import Step
    from thoth.conversations import State

    window, _ = drawer()
    resized(window, 1600)
    window.show_canvas([(a_program(source=tmp_path), [])])
    shots = tuple(picture(tmp_path, f"shot-{i}.png", 200, 240) for i in range(5))
    turn = window.app.conversation.asked("show the screenshots")
    turn.steps.append(Step("read", ("screenshots",), pictures=shots))
    turn.end(State.DONE)
    window.refresh()
    split = window.canvas.get_ancestor(Gtk.Paned)
    split.set_position(1200)
    settle()

    assert window.canvas.get_mapped()
    split.set_position(600)
    settle()

    assert split.get_position() == 600
    shown = [p for p in pictures(window.transcript.scroller) if p.get_mapped()]
    assert len(shown) == len(shots)
    first = shown[0].compute_bounds(window)[1]
    last = shown[-1].compute_bounds(window)[1]
    assert last.get_y() > first.get_y()


def test_an_answers_changes_are_left_to_the_canvas_toolbar() -> None:
    """No icon by its time: Changes is opened from the Canvas (#195)."""
    from thoth.conversations import State
    from thoth.log import Change

    window, _ = drawer()
    turn = window.app.conversation.asked("add --times")
    turn.end(State.DONE)
    turn.changes.append(
        Change(
            "coin-flip: change",
            {"action": "revert_commit", "name": "coin-flip", "commit": "abc"},
            "coin-flip",
        )
    )
    window.refresh()
    from gi.repository import Gtk

    assert not any(
        isinstance(w, Gtk.Button) and w.get_icon_name() == "view-dual-symbolic"
        for w in widgets(window)
    )


def test_the_canvas_toolbar_sits_in_the_top_bar_and_opens_the_canvas() -> None:
    """No row of its own: Files, Changes, Terminal and Browser sit at the top
    bar's right, and any of them opens the Canvas."""
    from gi.repository import Gtk

    window, _ = drawer()
    header = next(w for w in widgets(window) if "harness-header" in w.get_css_classes())
    assert window.canvas.toolbar.get_parent() is header
    assert window.canvas.get_first_child() is not window.canvas.toolbar
    files = next(
        w
        for w in widgets(window.canvas.toolbar)
        if isinstance(w, Gtk.Button) and w.get_icon_name() == "folder-symbolic"
    )
    files.emit("clicked")
    assert window.canvas_toggle.get_active()


def test_what_is_picked_in_the_message_box_goes_with_the_question() -> None:
    from gi.repository import Gdk

    from thoth.picker import Entry, Reference

    readme = Entry("file", "/home/tester/Code/timer/README.md", "README.md", "")
    window, _ = drawer()
    window.present()
    window.app.offers["@"] = [readme]
    window.entry.get_buffer().set_text("fix @RE")
    none = Gdk.ModifierType(0)
    window.picker.key(None, Gdk.KEY_Tab, 0, none)
    window.composer._composer_key(None, Gdk.KEY_Return, 0, none)
    assert window.app.referenced == [(Reference(readme, 4, 14),)]


def test_what_is_picked_in_the_message_box_goes_with_a_message_sent_now() -> None:
    from gi.repository import Gdk

    from thoth.picker import Entry, Reference

    readme = Entry("file", "/home/tester/Code/timer/README.md", "README.md", "")
    window, _ = drawer()
    window.present()
    window.app.offers["@"] = [readme]
    window.entry.get_buffer().set_text("fix @RE")
    window.picker.key(None, Gdk.KEY_Tab, 0, Gdk.ModifierType(0))
    window.composer._cut_in(None)
    assert window.app.referenced == [(Reference(readme, 4, 14),)]


def test_tokens_in_the_message_box_follow_the_theme() -> None:
    from tests.test_style import DAWN, OBSIDIAN
    from thoth.style import token_colours
    from thoth.ui.drawer import Drawer

    app = FakeApp()
    app.look.theme = OBSIDIAN
    window = Drawer(app)
    token = window.picker.token.props
    assert token.foreground_rgba.to_string() == "rgb(124,138,235)"
    app.look.theme = DAWN
    window.refresh(restyle=True)
    accent = token_colours(DAWN)[0].lstrip("#")
    rgb = ",".join(str(int(accent[i : i + 2], 16)) for i in (0, 2, 4))
    assert token.foreground_rgba.to_string() == f"rgb({rgb})"


def test_the_context_ring_follows_the_theme() -> None:
    from tests.test_style import DAWN, OBSIDIAN
    from thoth.context import Slice
    from thoth.style import ring_colours
    from thoth.ui.drawer import Drawer

    app = FakeApp()
    app.look.theme = OBSIDIAN
    window = Drawer(app)
    panel = window.conversation_panel
    panel.show_context([Slice("questions", 10), Slice("free", 90)], 10, 100)
    ring = panel.ring
    assert ring.colour == ring_colours(OBSIDIAN).at(0.0)
    app.look.theme = DAWN
    window.refresh(restyle=True)
    assert ring.colour == ring_colours(DAWN).at(0.0)


def test_opening_the_picker_fetches_what_it_offers_afresh() -> None:
    from thoth.picker import Entry

    window, _ = drawer()
    window.present()
    window.app.offers["@"] = [Entry("file", "/p/README.md", "README.md", "")]
    window.entry.get_buffer().insert_at_cursor("@")
    window.entry.get_buffer().insert_at_cursor("R")
    assert window.app.offers_fetched == 1


def test_settings_hold_the_persons_connectors_beside_their_providers() -> None:
    from tests.gtk.conftest import now, texts
    from tests.gtk.test_providers_page import FakeAccounts
    from thoth.connectors import Connector, State

    window, _ = drawer()
    app = window.app
    app.accounts = FakeAccounts()
    app.background = now
    app.open_page = lambda _url: None
    app.choose_model = lambda _model: None
    app.set_auto_mode = lambda _on: None
    app.connector_jobs = SimpleNamespace(
        read=lambda: [Connector("wiki", url="https://w.example/mcp")],
        save=lambda _c: True,
        remove=lambda _n: True,
    )
    app.connector_states = lambda: {"wiki": State("connected")}
    window.show_providers()
    shown = texts(window)
    assert "MCP" in shown
    assert "https://w.example/mcp" in shown and "Connected" in shown


def test_the_rail_has_a_tick_per_question_and_a_click_scrolls_to_it() -> None:
    from tests.gtk.test_composer_picker import settle
    from tests.gtk.test_rail import marks

    window, _ = drawer()
    window.set_default_size(420, 700)
    window.present()
    for n in range(3):
        turn = window.app.conversation.asked(f"question {n}")
        turn.answer = "an answer that runs on\n\n" * 20
    window.refresh()
    settle()
    assert len(marks(window.transcript.rail)) == 3
    click = next(
        c
        for c in marks(window.transcript.rail)[0].observe_controllers()
        if c.__class__.__name__ == "GestureClick"
    )
    click.emit("released", 1, 4.0, 4.0)
    settle()
    assert window.transcript.scroller.get_vadjustment().get_value() == 0


def test_the_current_tick_follows_the_scroll() -> None:
    from tests.gtk.test_composer_picker import settle

    window, _ = drawer()
    window.set_default_size(420, 700)
    window.present()
    for n in range(4):
        turn = window.app.conversation.asked(f"question {n}")
        turn.answer = "an answer that runs on\n\n" * 32
    window.refresh()
    settle()
    view = window.transcript.scroller.get_vadjustment()
    view.set_value(view.get_upper())
    settle()
    window.refresh()
    at_foot = [tick.current for tick in window.transcript.rail._ticks]
    # A refresh near the foot keeps to the newest answer once the loop runs.
    settle()
    view.set_value(0)
    settle()
    window.refresh()
    at_head = [tick.current for tick in window.transcript.rail._ticks]
    assert at_foot == [False, False, False, True]
    assert at_head == [True, False, False, False]


def test_the_conversation_keeps_its_scrollbar_beside_the_rail() -> None:
    from gi.repository import Gtk

    window, _ = drawer()
    _across, down = window.transcript.scroller.get_policy()
    assert down == Gtk.PolicyType.AUTOMATIC


def test_a_conversation_that_fits_on_one_screen_has_no_rail() -> None:
    from tests.gtk.test_composer_picker import settle

    window, _ = drawer()
    window.set_default_size(420, 700)
    window.present()
    for n in range(2):
        window.app.conversation.asked(f"question {n}").answer = "short"
    window.refresh()
    settle()
    window.refresh()
    assert not window.transcript.rail.get_visible()


def shown_widgets(width: int, expanded: bool = True):
    from tests.gtk.test_composer_picker import settle

    window, _ = drawer()
    window.set_default_size(width, 800)
    window.present()
    if expanded:
        window.app.expand = lambda _expanded: None
        window.expand_button.emit("clicked")
    settle()
    window.panel_toggle.set_active(True)
    settle()
    return window


def test_with_room_beside_the_messages_the_widgets_float_there() -> None:
    # Wide enough with the sidebar open beside the Conversation.
    window = shown_widgets(2100)
    overlay = window.conversation_panel.get_ancestor(Gtk.Overlay)
    assert window.transcript.scroller.get_ancestor(Gtk.Overlay) is overlay
    assert window.conversation_panel.get_visible()
    assert window.transcript.clamp.get_margin_start() == 0


def test_with_less_room_the_messages_move_over_for_the_widgets() -> None:
    from thoth.widgets_place import GAP

    window = shown_widgets(1000)
    card = window.conversation_panel.get_size_request()[0]
    assert window.transcript.clamp.get_margin_start() == card + 2 * GAP
    assert window.composer_clamp.get_margin_start() == card + 2 * GAP


def test_shrunk_there_are_no_widgets_nor_their_button() -> None:
    window = shown_widgets(440)
    assert not window.conversation_panel.get_visible()
    assert not window.panel_toggle.get_visible()
    assert window.transcript.clamp.get_margin_start() == 0


def test_the_drawer_shows_no_widgets_however_wide() -> None:
    window = shown_widgets(2100, expanded=False)
    assert not window.conversation_panel.get_visible()
    assert not window.panel_toggle.get_visible()


def test_with_the_canvas_open_the_widgets_stay_while_there_is_room() -> None:
    from tests.gtk.test_composer_picker import settle
    from thoth.widgets_place import GAP

    window = shown_widgets(2400)
    window.canvas.set_visible(True)
    # Too narrow for the margin, wide enough for a column.
    window.canvas.get_parent().set_position(1100)
    settle()
    card = window.conversation_panel.get_size_request()[0]
    assert window.conversation_panel.get_visible()
    assert window.transcript.clamp.get_margin_start() == card + 2 * GAP


def test_widening_the_canvas_until_there_is_no_room_takes_the_widgets_away() -> None:
    from tests.gtk.test_composer_picker import settle

    window = shown_widgets(2400)
    window.canvas.set_visible(True)
    window.canvas.get_parent().set_position(500)
    settle()
    assert not window.conversation_panel.get_visible()
    assert window.transcript.clamp.get_margin_start() == 0


def test_each_widget_is_a_card_of_its_own() -> None:
    from tests.gtk.conftest import widgets

    window, _ = drawer()
    cards = [w for w in widgets(window.conversation_panel) if w.has_css_class("card")]
    assert len(cards) == 4


def test_the_conversation_panel_is_filled_as_it_comes_on_screen() -> None:
    window = shown_widgets(2100)
    assert window.app.panel_updates >= 1


def test_the_messages_are_never_under_the_cards_however_wide_they_draw() -> None:
    from tests.gtk.test_composer_picker import settle
    from thoth.context import Slice
    from thoth.widgets_place import GAP

    window = shown_widgets(1000)
    # A context grid is the widest thing a card holds.
    window.conversation_panel.show_context(
        [Slice("questions", 10), Slice("free", 90)], used=10, window=100
    )
    window._place_widgets()
    settle()
    panel = window.conversation_panel
    right = panel.get_margin_start() + panel.get_width()
    assert window.transcript.clamp.get_margin_start() >= right + GAP


def test_settings_hold_the_skills_beside_the_connectors() -> None:
    from tests.gtk.conftest import now, texts
    from tests.gtk.test_providers_page import FakeAccounts
    from thoth.skill_rules import SkillInfo

    window, _ = drawer()
    app = window.app
    app.accounts = FakeAccounts()
    app.background = now
    app.open_page = lambda _url: None
    app.choose_model = lambda _model: None
    app.set_auto_mode = lambda _on: None
    review = SkillInfo("review", "Review", "Review a change", "/x/SKILL.md", "")
    app.read_skills = lambda: [review]
    window.show_providers()
    shown = texts(window)
    assert "Skills" in shown
    assert "Review" in shown


def test_opening_the_model_menu_lists_the_models_the_accounts_reach() -> None:
    """With its search focused, the model in use first, and each model's
    Provider named (#222)."""
    from types import SimpleNamespace

    from tests.gtk.conftest import now
    from thoth.accounts import ModelInfo, Provider
    from thoth.engine import ModelRef

    sol = ModelInfo(ModelRef("openai", "gpt-6-sol"), "GPT-6 Sol", family="gpt-6")
    pickle = ModelInfo(ModelRef("opencode", "big-pickle"), "Big Pickle")
    window, _ = drawer()
    app = window.app
    app.background = now
    app.models = Models(sol.ref, None)
    app.accounts = SimpleNamespace(
        models=lambda: [pickle, sol],
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    window.present()
    window.composer.model_menu.set_active(True)
    rows = [row.model.name for row in window.composer.model_list.list]
    assert rows == ["GPT-6 Sol", "Big Pickle"]
    assert "OpenAI" in texts(window.composer.model_list)
    # The popover maps on the main loop; with no window manager under Xvfb
    # no window is active, so ask the popover which widget it focuses.
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)
    search = window.composer.model_list.search
    focused = search.get_root().get_focus()
    assert focused is not None and (focused is search or focused.is_ancestor(search))


def test_the_model_button_shows_the_models_name_and_its_makers_icon() -> None:
    """As the model's row in the menu does, not "openai / gpt-6-sol"."""
    from types import SimpleNamespace

    from tests.gtk.conftest import now
    from thoth.accounts import ModelInfo, Provider
    from thoth.engine import ModelRef

    sol = ModelInfo(ModelRef("openai", "gpt-6-sol"), "GPT-6 Sol", family="gpt-6")
    app = FakeApp()
    app.background = now
    app.models = Models(sol.ref, None)
    app.accounts = SimpleNamespace(
        models=lambda: [sol],
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    from thoth.ui.drawer import Drawer

    window = Drawer(app)
    window.refresh()
    composer = window.composer
    assert composer.model_label.get_text() == "GPT-6 Sol"
    icons = [
        w.get_icon_name()
        for w in widgets(composer.model_menu)
        if isinstance(w, Gtk.Image)
    ]
    assert "osiris-provider-openai-symbolic" in icons
    assert composer.model_menu.get_tooltip_text() == "OpenAI, gpt-6-sol"


def test_the_model_button_names_the_provider_when_two_offer_the_model() -> None:
    from types import SimpleNamespace

    from tests.gtk.conftest import now
    from thoth.accounts import ModelInfo, Provider
    from thoth.engine import ModelRef

    sol = ModelInfo(ModelRef("openai", "gpt-6-sol"), "GPT-6 Sol", family="gpt-6")
    routed = ModelInfo(ModelRef("openrouter", "gpt-6-sol"), "GPT-6 Sol")
    app = FakeApp()
    app.background = now
    app.models = Models(sol.ref, None)
    app.accounts = SimpleNamespace(
        models=lambda: [sol, routed],
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    from thoth.ui.drawer import Drawer

    window = Drawer(app)
    window.refresh()
    assert "OpenAI" in texts(window.composer.model_menu)


def test_the_model_button_reads_the_models_again_until_it_has_them() -> None:
    """Review of PR 150: before the Engine connects the accounts list no
    models, and the button kept the bare id from then on."""
    from types import SimpleNamespace

    from tests.gtk.conftest import now
    from thoth.accounts import ModelInfo, Provider
    from thoth.engine import ModelRef

    sol = ModelInfo(ModelRef("openai", "gpt-6-sol"), "GPT-6 Sol", family="gpt-6")
    lists = [[], [sol]]
    app = FakeApp()
    app.background = now
    app.models = Models(sol.ref, None)
    app.accounts = SimpleNamespace(
        models=lambda: lists.pop(0) if len(lists) > 1 else lists[0],
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    from thoth.ui.drawer import Drawer

    window = Drawer(app)
    window.refresh()
    assert window.composer.model_label.get_text() == "gpt-6-sol"
    window.refresh()
    assert window.composer.model_label.get_text() == "GPT-6 Sol"


def test_the_model_button_reads_the_models_again_after_a_failed_read() -> None:
    """Review of PR 150, round 2: background work that fails never calls
    back, and the service can be reached while the Engine's read fails."""
    from types import SimpleNamespace

    from thoth.accounts import ModelInfo, Provider
    from thoth.engine import ModelRef

    sol = ModelInfo(ModelRef("openai", "gpt-6-sol"), "GPT-6 Sol", family="gpt-6")
    reads = [OSError("timed out")]

    def models() -> list[ModelInfo]:
        if reads:
            raise reads.pop()
        return [sol]

    def background(work, done) -> None:
        try:
            result = work()
        except OSError:
            return
        done(result)

    app = FakeApp()
    app.background = background
    app.models = Models(sol.ref, None)
    app.accounts = SimpleNamespace(
        models=models,
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    from thoth.ui.drawer import Drawer

    window = Drawer(app)
    window.show_history(
        SidebarView((), (ConversationRow("old", "Timer", model=sol.ref),))
    )
    past = next(r for r in window.sidebar.list if r.action == "old")
    window.refresh()
    assert past.get_tooltip_text() == "gpt-6-sol"
    window.refresh()
    assert past.get_tooltip_text() == "GPT-6 Sol"
    assert window.composer.model_label.get_text() == "GPT-6 Sol"


def test_a_refresh_with_the_same_model_leaves_the_button_as_it_is() -> None:
    """Review of PR 150, round 2: each word streamed in refreshes the
    drawer, and the maker's mark was made again every time."""
    from types import SimpleNamespace

    from tests.gtk.conftest import now
    from thoth.accounts import ModelInfo, Provider
    from thoth.engine import ModelRef

    sol = ModelInfo(ModelRef("openai", "gpt-6-sol"), "GPT-6 Sol", family="gpt-6")
    app = FakeApp()
    app.background = now
    app.models = Models(sol.ref, None)
    app.accounts = SimpleNamespace(
        models=lambda: [sol],
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    from thoth.ui.drawer import Drawer

    window = Drawer(app)
    window.refresh()

    def marks() -> list[Gtk.Widget]:
        return [
            w for w in widgets(window.composer.model_menu) if isinstance(w, Gtk.Image)
        ]

    before = marks()
    window.refresh()
    assert all(a is b for a, b in zip(marks(), before, strict=True))


def test_the_model_button_shows_the_id_once_the_menu_lists_no_models() -> None:
    """Review of PR 150, round 3: after the last Provider is signed out the
    menu lists nothing, and the button kept the old name."""
    from types import SimpleNamespace

    from tests.gtk.conftest import now
    from thoth.accounts import ModelInfo, Provider
    from thoth.engine import ModelRef

    sol = ModelInfo(ModelRef("openai", "gpt-6-sol"), "GPT-6 Sol", family="gpt-6")
    listed = [[sol]]
    app = FakeApp()
    app.background = now
    app.models = Models(sol.ref, None)
    app.accounts = SimpleNamespace(
        models=lambda: listed[0],
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    from thoth.ui.drawer import Drawer

    window = Drawer(app)
    window.refresh()
    listed[0] = []
    window.composer.model_menu.set_active(True)
    assert window.composer.model_label.get_text() == "gpt-6-sol"


def test_hiding_the_drawer_closes_the_model_menu() -> None:
    """Left open, the menu floated on the desktop on its own (#227)."""
    window, _ = drawer()
    window.present()
    window.composer.model_menu.set_active(True)
    window.hidden()
    assert not window.composer.model_menu.get_active()


def test_allow_everything_sits_beside_the_message_box_and_turns_auto_mode() -> None:
    """Where the person works, saying plainly what it does (#228)."""
    window, _ = drawer()
    turned: list[bool] = []
    window.app.set_auto_mode = turned.append
    switch = window.composer.allow_everything
    assert not switch.get_active()
    assert "Allow everything" in texts(window.composer.allow_line)
    assert "sudo" in window.composer.allow_line.get_tooltip_text()
    switch.set_active(True)
    assert turned == [True]


def test_allow_everything_follows_a_change_made_in_settings() -> None:
    """Without turning it again, which would restart the tool servers."""
    window, _ = drawer()
    turned: list[bool] = []
    window.app.set_auto_mode = turned.append
    window.app.in_auto_mode = True
    window.refresh()
    assert window.composer.allow_everything.get_active()
    assert turned == []


def test_a_drawer_minimised_by_the_desktop_closes_the_model_menu() -> None:
    """Show desktop and the like minimise it without Thoth's own close
    (review of #227)."""
    from types import SimpleNamespace

    from gi.repository import Gdk

    window, _ = drawer()
    window.present()
    window.composer.model_menu.set_active(True)
    minimised = SimpleNamespace(get_state=lambda: Gdk.ToplevelState.MINIMIZED)
    window._surface_state(minimised, None)
    assert not window.composer.model_menu.get_active()


def test_a_drawer_shown_again_leaves_the_model_menu_alone() -> None:
    from types import SimpleNamespace

    from gi.repository import Gdk

    window, _ = drawer()
    window.present()
    window.composer.model_menu.set_active(True)
    window._surface_state(SimpleNamespace(get_state=lambda: Gdk.ToplevelState(0)), None)
    assert window.composer.model_menu.get_active()


def test_allow_everything_sits_next_to_the_model_menu() -> None:
    """As decided on #228: beside the model menu, under the message box."""
    window, _ = drawer()
    assert window.composer.allow_line.get_next_sibling() is window.composer.model_menu


def test_the_model_menu_stays_inside_the_drawer_with_a_long_provider() -> None:
    """Centred on its button and as wide as a long Provider makes it, the menu
    ran past the drawer's edge."""
    from thoth.accounts import ModelInfo
    from thoth.engine import ModelRef

    pickle = ModelInfo(ModelRef("opencode", "big-pickle"), "Big Pickle")
    window, _ = drawer()
    window.present()
    window.composer.model_list.show_models(
        [pickle], pickle.ref, {"opencode": "OpenCode Console"}
    )
    context = GLib.MainContext.default()
    while context.pending():
        context.iteration(False)
    popover = window.composer.model_menu.get_popover()
    composer = window.composer.model_menu.get_parent().get_parent()
    assert popover.get_halign() == Gtk.Align.END
    width = window.composer.model_list.measure(Gtk.Orientation.HORIZONTAL, -1)[0]
    assert 0 < width <= composer.get_width()


def test_putting_the_drawer_away_stops_a_playing_video(tmp_path) -> None:
    """Review of #195, round 2: the drawer is slid away and minimised, never
    hidden, so a player that paused only on unmap played on with sound."""
    from tests.gtk.test_videos import Playing, video

    window, _ = drawer()
    turn = window.app.conversation.asked("what happens here?")
    turn.attachments = (video(tmp_path),)
    window.refresh()
    window.present()
    player = next(w for w in widgets(window) if isinstance(w, Gtk.Video))
    stream = Playing(83)
    player.set_media_stream(stream)
    stream.play()

    window.hidden()

    assert not stream.get_playing()


def test_a_conversation_with_fewer_turns_than_shown_is_drawn_again() -> None:
    """A question refused before the Conversation had a session never reached
    the service, so the service's copy that follows has fewer turns; the
    window kept the refused one and left the new answer on Thinking."""
    from thoth.conversations import State, Turn

    window, _ = drawer()
    refused = Turn("Colours?", state=State.FAILED, error="cannot see pictures")
    asked = Turn("Say hi in one word.")
    window.app.conversation.turns = [refused, asked]
    window.refresh()
    window.app.conversation.turns = [Turn("Say hi in one word.", "Hi", State.DONE)]

    window.refresh()

    assert len(window.transcript.views) == 1
    shown = texts(window.transcript)
    assert "Colours?" not in shown
    assert "Hi" in shown
