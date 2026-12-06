"""The window's side of an admin password request: the helper's D-Bus call,
a card in the Conversation whose command asks, answered once, by the person
or by lapsing (Osiris ADR 0018)."""

import time
from collections.abc import Callable
from typing import Protocol

from gi.repository import Gio, GLib, Gtk

from thoth.conversations import AdminClosed, AdminOpened, Change, Conversation
from thoth.permissions import (
    REFUSED,
    AdminCall,
    AdminRequest,
)
from thoth.ui.admin_card import AdminCard
from thoth.ui.admin_presenter import admin_view, expiry_text
from thoth.ui.admin_shown import AdminShown
from thoth.way_in import CardsClient, LocalAdmin


class AdminHost(Protocol):
    """What the admin cards read of the application, each time, as the
    Engine's process changes on each connect."""

    @property
    def engine_pid(self) -> int | None: ...

    def conversation_of(self, session: str) -> Conversation | None: ...

    def bring_up(self, session: str) -> None:
        """Show a session's Conversation, with the window open."""

    def refresh(self) -> object: ...


class AdminCards:
    """The admin password cards on screen, by session; ``shown`` is what is
    waiting for the person."""

    def __init__(
        self,
        ingress: LocalAdmin,
        call_of: Callable[[Gio.DBusMethodInvocation], AdminCall],
        host: AdminHost,
        client: CardsClient,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ingress = ingress
        self._client = client
        self._call_of = call_of
        self._host = host
        self._clock = clock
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
        self._ingress.ask(
            caller,
            command,
            call,
            engine=self._host.engine_pid,
            known=lambda session: self._host.conversation_of(session) is not None,
        )

    def changed(self, change: Change) -> None:
        if isinstance(change, AdminOpened):
            self._show(change)
        elif isinstance(change, AdminClosed):
            self._close(change.session)

    def _show(self, opened: AdminOpened) -> None:
        session, request = opened.session, opened.request
        card = AdminCard(
            admin_view(request, clock=self._clock),
            on_allow=lambda password: self.answer(session, password),
            on_deny=lambda: self.answer(session, None),
        )

        deadline = request.expires_at
        assert deadline is not None

        def tick() -> bool:
            expiry = expiry_text(deadline, self._clock)
            if expiry is None:
                self._expire(session)
                return False
            card.set_expiry(expiry)
            return True

        lapse = GLib.timeout_add_seconds(1, tick)
        self.shown[session] = AdminShown(request, card, lapse)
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
        self._client.answer_admin(session, password)

    def _expire(self, session: str) -> bool:
        return self._client.expire_admin(session)

    def _close(self, session: str) -> None:
        shown = self.shown.pop(session, None)
        if shown is not None:
            GLib.source_remove(shown.lapse)
        self._host.refresh()
