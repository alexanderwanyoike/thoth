"""Where the person asks: the text, the model, Allow everything, Send and
Send now, and the picker that offers what can be mentioned."""

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from gi.repository import Gdk, GLib, Gtk, Pango

from thoth.conversations import Conversation
from thoth.engine import Attachment, ModelRef, Question
from thoth.model_menu import ButtonFace, KnownModels, button_face, effort_view
from thoth.picker import Entry
from thoth.settings import Models
from thoth.ui.badge import badge
from thoth.ui.composer_attachments import ComposerAttachments
from thoth.ui.composer_intake import ComposerIntake
from thoth.ui.composer_picker import Picker
from thoth.ui.composer_tiles import ComposerTiles
from thoth.ui.effort_panel import EffortPanel
from thoth.ui.maker_icon import maker_icon
from thoth.ui.model_menu import ModelMenu
from thoth.ui.project_menu import ProjectMenu
from thoth.way_in import AccountsClient


class ComposerHost(Protocol):
    """What the composer needs of the application."""

    conversation: Conversation

    @property
    def accounts(self) -> AccountsClient: ...

    @property
    def models(self) -> Models: ...

    @property
    def in_auto_mode(self) -> bool: ...

    def set_auto_mode(self, on: bool) -> None: ...

    def offered(self, sign: str) -> list[Entry]: ...

    def refresh_offers(self) -> None: ...

    def ask(self, question: Question) -> None: ...

    def send_now(self, question: Question) -> None: ...

    def stop(self) -> None: ...

    def unqueue(self, message: str) -> str: ...

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    def choose_model(self, model: ModelRef) -> None: ...

    def keep_attachment(self, source: Path, name: str) -> Attachment: ...


#: What Allow everything does, said where it is switched.
ALLOW_EVERYTHING = (
    "Osiris goes ahead without asking, unless one of your rules "
    "denies it. A command with sudo still asks for your password."
)


class Composer(Gtk.Box):
    def __init__(
        self,
        app: ComposerHost,
        *,
        on_refresh: Callable[[], None],
        on_providers: Callable[[], None],
        on_models: Callable[[KnownModels], None],
        project_menu: ProjectMenu,
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._app = app
        self._on_refresh = on_refresh
        self._on_providers = on_providers
        self._on_models = on_models
        self._available = True
        self.entry = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR,
            accepts_tab=False,
            hexpand=True,
            top_margin=6,
            bottom_margin=6,
        )
        self.entry.add_css_class("harness-input")
        placeholder = Gtk.Label(
            label="Ask Osiris",
            xalign=0,
            valign=Gtk.Align.START,
            margin_top=6,
            can_target=False,
        )
        placeholder.add_css_class("harness-meta")
        self.entry.get_buffer().connect(
            "changed", lambda b: placeholder.set_visible(b.get_char_count() == 0)
        )
        enter = Gtk.EventControllerKey()
        enter.connect("key-pressed", self._composer_key)
        self.entry.add_controller(enter)
        typed = Gtk.Overlay(child=self.entry)
        typed.add_overlay(placeholder)

        self.model_label = Gtk.Label(ellipsize=Pango.EllipsizeMode.END)
        self.model_label.add_css_class("harness-meta")
        self.model_list = ModelMenu(
            on_chosen=self._model_chosen,
            on_providers=self._providers_chosen,
            on_close=lambda: self.model_menu.popdown(),
        )
        self._in_use: ModelRef | None = None
        self._known = KnownModels()
        self._face: ButtonFace | None = None
        # Set while a read is out, so a refresh per event asks once.
        self._gathering = False
        self.effort_panel = EffortPanel(
            on_chosen=self._level_chosen, on_models=self._show_model_list
        )
        self.model_menu = self._model_button()
        self.project_menu = project_menu
        self.send = Gtk.Button(
            icon_name="go-up-symbolic", tooltip_text="Ask", valign=Gtk.Align.CENTER
        )
        self.send.add_css_class("harness-send")
        self.send.connect("clicked", self._send_or_stop)
        self.send_now = Gtk.Button(
            icon_name="media-skip-forward-symbolic",
            valign=Gtk.Align.CENTER,
            visible=False,
            tooltip_text="Send now: stop what Osiris is doing and take this instead",
        )
        self.send_now.add_css_class("flat")
        self.send_now.connect("clicked", self._cut_in)
        self.allow_everything = Gtk.Switch(
            active=app.in_auto_mode, valign=Gtk.Align.CENTER
        )
        self._allowing = self.allow_everything.connect(
            "notify::active", lambda s, _p: self._app.set_auto_mode(s.get_active())
        )
        allowing = Gtk.Label(label="Allow everything")
        allowing.add_css_class("harness-meta")
        self.allow_line = Gtk.Box(spacing=6, tooltip_text=ALLOW_EVERYTHING)
        self.allow_line.append(self.allow_everything)
        self.allow_line.append(allowing)
        self.attach = self._attach_button()
        self.add_css_class("harness-composer")
        self._attachment_parts()
        self.append(self.tiles)
        self.append(typed)
        self.append(self._controls())
        self.picker = Picker(
            self.entry,
            self._app.offered,
            anchor=self,
            on_open=lambda _sign: self._app.refresh_offers(),
        )

    def _attach_button(self) -> Gtk.Button:
        attach = Gtk.Button(
            icon_name="mail-attachment-symbolic",
            tooltip_text="Attach pictures or videos",
            valign=Gtk.Align.CENTER,
        )
        attach.add_css_class("flat")
        attach.connect("clicked", self._attach_chosen)
        return attach

    def _attachment_parts(self) -> None:
        """The tiles above the text, and the paste, drop and dialog that
        fill them."""
        self.attachments = ComposerAttachments(
            self._app.keep_attachment, self._app.background, self._attachments_changed
        )
        self.tiles = ComposerTiles(on_remove=self.attachments.remove)
        self.intake = ComposerIntake(
            self.entry,
            self.attachments,
            Path(GLib.get_user_runtime_dir()) / "osiris" / "harness" / "pasted",
        )
        self.add_controller(self.intake.drop_target)

    def _controls(self) -> Gtk.Box:
        """The row under the text, pushed to its end."""
        controls = Gtk.Box(spacing=6)
        controls.append(self.attach)
        controls.append(Gtk.Box(hexpand=True))
        for control in (
            self.allow_line,
            self.model_menu,
            self.project_menu,
            self.send_now,
            self.send,
        ):
            controls.append(control)
        return controls

    def _model_button(self) -> Gtk.MenuButton:
        """The model in use, by its maker's mark and its name, opening the
        model menu."""
        self._model_face = Gtk.Box(spacing=4)
        self._model_face.append(Gtk.Image(icon_name="pan-down-symbolic"))
        self._maker_mark: Gtk.Widget = Gtk.Box()
        self._model_face.append(self._maker_mark)
        self._model_face.append(self.model_label)
        self.level_label = Gtk.Label(visible=False)
        self.level_label.add_css_class("harness-meta")
        self.level_label.add_css_class("dim-label")
        self._model_face.append(self.level_label)
        self._provider_label = Gtk.Label(visible=False)
        self._provider_label.add_css_class("dim-label")
        self._model_face.append(self._provider_label)
        popover = Gtk.Popover(
            child=self.model_list, halign=Gtk.Align.END, has_arrow=False
        )
        popover.add_css_class("harness-model-popover")
        button = Gtk.MenuButton(
            child=self._model_face,
            tooltip_text="Model",
            popover=popover,
        )
        button.add_css_class("flat")
        button.connect("notify::active", self._models_shown)
        return button

    def show_state(
        self,
        *,
        busy: bool,
        model: ModelRef | None,
        auto_mode: bool,
        available: bool = True,
    ) -> None:
        """Send is Stop while Osiris works, when Send now shows too; the model
        in use and Allow everything as they are now."""
        # Settings may have turned it; following is not turning it again.
        with self.allow_everything.handler_block(self._allowing):
            self.allow_everything.set_active(auto_mode)
        self._available = available
        for control in (
            self.send,
            self.send_now,
            self.model_menu,
            self.allow_everything,
        ):
            control.set_sensitive(available)
        self.send.set_icon_name(
            "media-playback-stop-symbolic" if busy else "go-up-symbolic"
        )
        self.send.set_tooltip_text("Stop" if busy else "Ask")
        self.send_now.set_visible(busy)
        self.attachments.osiris_is(busy=busy)
        self._in_use = model
        self._draw_model()
        if not self._known.models and not self._gathering:
            self._read_for_button()

    def _read_for_button(self) -> None:
        """Read the models for the button, again at the next refresh until
        some come back."""
        accounts = self._app.accounts
        self._gathering = True

        def quietly() -> KnownModels:
            try:
                return _known_models(accounts)
            except Exception:
                # The button keeps the id meanwhile; the menu's own read
                # reports what goes wrong.
                return KnownModels()

        def found(known: KnownModels) -> None:
            self._gathering = False
            # Empty here may be a failed read, so the list known is kept.
            if known.models:
                self._keep(known)

        self._app.background(quietly, found)

    def _keep(self, known: KnownModels) -> None:
        self._known = known
        self._on_models(known)
        self._draw_model()

    def _draw_model(self) -> None:
        face = button_face(self._in_use, self._known)
        if face == self._face:
            return
        self._face = face
        self.model_label.set_text(face.name)
        self.level_label.set_text(face.level)
        self.level_label.set_visible(bool(face.level))
        self._provider_label.set_text(face.provider)
        self._provider_label.set_visible(bool(face.provider))
        self.model_menu.set_tooltip_text(face.tooltip)
        mark = (
            badge(maker_icon(face.maker), face.name, 16) if face.marked else Gtk.Box()
        )
        self._model_face.insert_child_after(mark, self._maker_mark)
        self._model_face.remove(self._maker_mark)
        self._maker_mark = mark

    def draft(self, text: str) -> None:
        """Write a request in the input, for the person to read and send,
        after anything they had typed."""
        buffer = self.entry.get_buffer()
        typed = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        buffer.set_text(f"{typed.rstrip()}\n\n{text}" if typed.strip() else text)
        self.entry.grab_focus()

    def _ask(self) -> None:
        self._submit(self._app.ask)

    def _submit(self, send: Callable[[Question], None]) -> None:
        if not self._available:
            return
        buffer = self.entry.get_buffer()
        text = buffer.get_text(
            buffer.get_start_iter(), buffer.get_end_iter(), False
        ).strip()
        if not self.attachments.ready(busy=self._app.conversation.busy):
            return
        if text or self.attachments.attached:
            buffer.set_text("")
            attached = self.attachments.take()
            self._attachments_changed()
            send(Question(text, self.picker.references(text), attached))

    def _attach_chosen(self, _button: Gtk.Button) -> None:
        root = self.get_root()
        self.intake.open_dialog(root if isinstance(root, Gtk.Window) else None)

    def _attachments_changed(self) -> None:
        self.tiles.draw(self.attachments.held, self.attachments.problem)

    def _composer_key(
        self,
        _controller: Gtk.EventControllerKey,
        keyval: int,
        _code: int,
        state: Gdk.ModifierType,
    ) -> bool:
        # Enter asks; Shift+Enter starts a new line.
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not (
            state & Gdk.ModifierType.SHIFT_MASK
        ):
            self._ask()
            return True
        return False

    def _send_or_stop(self, _button: Gtk.Button) -> None:
        if not self._available:
            return
        if self._app.conversation.busy:
            self._hold_back()
            self._app.stop()
        else:
            self._ask()

    def _cut_in(self, _button: Gtk.Button) -> None:
        self._submit(self._app.send_now)

    def _hold_back(self) -> None:
        """Messages still waiting go back to the composer, sent to no one."""
        held = [
            self._app.unqueue(waiting.message)
            for waiting in list(self._app.conversation.waiting)
        ]
        if held:
            self.entry.get_buffer().set_text("\n\n".join(held))
        self._on_refresh()

    def _models_shown(self, button: Gtk.MenuButton, _spec: object) -> None:
        """The effort panel for a model with levels, else the model list."""
        if not button.get_active():
            return
        view = effort_view(self._in_use, self._known)
        if view is not None:
            self.effort_panel.show_view(view)
            self._open(self.effort_panel)
            return
        self._show_model_list()

    def _show_model_list(self) -> None:
        self._open(self.model_list)
        self.model_list.search.set_text("")
        self.model_list.search.grab_focus()
        in_use = self._app.conversation.model_in_play(self._app.models.default)
        accounts = self._app.accounts

        def found(known: KnownModels) -> None:
            self._keep(known)
            self.model_list.show_models(
                list(known.models), in_use, dict(known.providers)
            )

        self._app.background(lambda: _known_models(accounts), found)

    def _open(self, child: Gtk.Widget) -> None:
        popover = self.model_menu.get_popover()
        if popover is not None:
            popover.set_child(child)

    def _level_chosen(self, chosen: ModelRef) -> None:
        """Unlike a model, a level leaves the panel open to try another."""
        self._app.choose_model(chosen)
        self._on_refresh()

    def _model_chosen(self, chosen: ModelRef) -> None:
        self.model_menu.popdown()
        self._app.choose_model(chosen)
        self._on_refresh()

    def _providers_chosen(self) -> None:
        self.model_menu.popdown()
        self._on_providers()


def _known_models(accounts: AccountsClient) -> KnownModels:
    return KnownModels(
        tuple(accounts.models()),
        tuple((p.id, p.name) for p in accounts.providers()),
    )
