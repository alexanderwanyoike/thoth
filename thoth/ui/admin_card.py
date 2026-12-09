"""The admin password card: sudo, run by Osiris in this Conversation, asks for
the administrator password (ADR 0018).

What it says is decided in thoth/ui/admin_presenter.py. The password goes
from the entry to on_allow and nowhere else; the entry is emptied as it
goes.
"""

from collections.abc import Callable

from gi.repository import Gtk, Pango

from thoth.ui.admin_presenter import AdminView, password_given
from thoth.ui.problem_label import ProblemLabel


class AdminCard(Gtk.Box):
    def __init__(
        self,
        view: AdminView,
        *,
        on_allow: Callable[[str], None],
        on_deny: Callable[[], None],
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("harness-admin")
        self._on_allow = on_allow
        self._on_deny = on_deny
        heading = Gtk.Label(label=view.heading, xalign=0, wrap=True)
        heading.add_css_class("heading")
        self.append(heading)
        command = Gtk.Label(
            label=view.command,
            xalign=0,
            wrap=True,
            selectable=True,
            wrap_mode=Pango.WrapMode.WORD_CHAR,
        )
        command.add_css_class("monospace")
        command.add_css_class("harness-admin-command")
        self.append(command)
        if view.note is not None:
            note = Gtk.Label(label=view.note, xalign=0, wrap=True)
            note.add_css_class("harness-meta")
            self.append(note)

        self._expiry = Gtk.Label(xalign=0)
        self._expiry.add_css_class("harness-meta")
        self.set_expiry(view.expiry)
        self.append(self._expiry)
        self.entry = Gtk.PasswordEntry(placeholder_text="Password", hexpand=True)
        self.entry.connect("activate", lambda _e: self._allow())
        deny = Gtk.Button(label="Deny")
        deny.connect("clicked", lambda _b: self._deny())
        allow = Gtk.Button(label="Allow")
        allow.add_css_class("suggested-action")
        allow.connect("clicked", lambda _b: self._allow())
        actions = Gtk.Box(spacing=6)
        actions.append(self.entry)
        actions.append(deny)
        actions.append(allow)
        self.append(actions)
        self.problem = ProblemLabel()
        self.append(self.problem)

    def set_expiry(self, expiry: str | None) -> None:
        self._expiry.set_visible(expiry is not None)
        self._expiry.set_text(expiry or "")

    def _allow(self) -> None:
        password = password_given(self.entry.get_text())
        if password is None:
            return
        self.entry.set_text("")
        self._on_allow(password)

    def _deny(self) -> None:
        self.entry.set_text("")
        self._on_deny()
