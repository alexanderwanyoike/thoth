"""The window's side of an admin password request: the helper's D-Bus call,
a card in the Conversation whose command asks, answered once, by the person
or by lapsing (Osiris ADR 0018)."""

from collections.abc import Callable
from typing import Protocol

from gi.repository import Gio, GLib, Gtk

from thoth.conversations import Conversation
from thoth.permissions import (
    HARNESS_GIVES_UP,
    REFUSED,
    AdminCall,
    AdminRequest,
    AdminRequests,
    Show,
)
from thoth.ui.admin_card import AdminCard
from thoth.ui.admin_presenter import admin_view
from thoth.ui.admin_shown import AdminShown


class AdminHost(Protocol):
    """What the admin cards read of the application, each time, as the
    Engine's process changes on each connect."""

    engine_pid: int | None

    def conversation_of(self, session: str) -> Conversation | None: ...

    def bring_up(self, session: str) -> None:
        """Show a session's Conversation, with the window open."""

    def refresh(self) -> object: ...


class AdminCards:
    """The admin password cards on screen, by session; ``shown`` is what is
    waiting for the person."""

    def __init__(
        self,
        requests: AdminRequests,
        call_of: Callable[[Gio.DBusMethodInvocation], AdminCall],
        host: AdminHost,
    ) -> None:
        self._requests = requests
        self._call_of = call_of
        self._host = host
        self.shown: dict[str, AdminShown] = {}

    def method_call(
        self,
        connection: Gio.DBusConnection,
        sender: str,
        _path: str,
        _interface: str,
        _method: str,
        parameters: GLib.Variant,
        invocation: Gio.DBusMethodInvocation,
    ) -> None:
        """The helper asks; who it is comes from the bus, never from what it
        says about itself."""
        command, _prompt = parameters.unpack()

        call = self._call_of(invocation)

        def identified(bus: Gio.DBusConnection, result: Gio.AsyncResult) -> None:
            try:
                (pid,) = bus.call_finish(result).unpack()
            except GLib.Error:
                call.refuse(REFUSED, "the caller is unknown")
                return
            self.asked(pid, command, call)

        connection.call(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "GetConnectionUnixProcessID",
            GLib.Variant("(s)", (sender,)),
            GLib.VariantType("(u)"),
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            identified,
        )

    def asked(self, caller: int, command: list[str], call: AdminCall) -> None:
        shown = self._requests.ask(
            caller,
            command,
            call,
            engine=self._host.engine_pid,
            known=lambda session: self._host.conversation_of(session) is not None,
        )
        conversation = (
            None if shown is None else self._host.conversation_of(shown.session)
        )
        if shown is not None and conversation is not None:
            self._show(shown, conversation)

    def _show(self, shown: Show, conversation: Conversation) -> None:
        session, request = shown.session, shown.request
        card = AdminCard(
            admin_view(request),
            on_allow=lambda password: self.answer(session, password),
            on_deny=lambda: self.answer(session, None),
        )

        def lapsed() -> bool:
            self.answer(session, None)
            # GLib.SOURCE_REMOVE, which GI leaves untyped: the timer runs once.
            return False

        lapse = GLib.timeout_add_seconds(HARNESS_GIVES_UP, lapsed)
        self.shown[session] = AdminShown(request, card, lapse)
        conversation.needs_password(request)
        self._host.bring_up(session)
        self._host.refresh()
        card.entry.grab_focus()

    def card(self, request: AdminRequest) -> Gtk.Widget:
        """The card for a waiting request, the same one each time it is drawn,
        as a password half typed must survive a redraw."""
        for shown in self.shown.values():
            if shown.request is request:
                return shown.card
        return Gtk.Box()

    def answer(self, session: str, password: str | None) -> None:
        shown = self.shown.pop(session, None)
        if shown is not None:
            GLib.source_remove(shown.lapse)
        if not self._requests.answer(session, password):
            return
        conversation = self._host.conversation_of(session)
        if conversation is not None:
            conversation.password_answered()
        self._host.refresh()
