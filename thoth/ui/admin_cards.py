"""Draw admin password cards reported by the client."""

import time
from collections.abc import Callable
from typing import Protocol

from gi.repository import GLib, Gtk

from thoth.conversations import AdminClosed, AdminOpened, Change
from thoth.permissions import AdminRequest
from thoth.ui.admin_card import AdminCard
from thoth.ui.admin_presenter import admin_view, expiry_text
from thoth.ui.admin_shown import AdminShown
from thoth.way_in import CardsClient


class AdminHost(Protocol):
    def bring_up(self, session: str) -> None:
        """Show a session's Conversation, with the window open."""

    def refresh(self) -> object: ...


class AdminCards:
    """The admin password cards on screen, by session; ``shown`` is what is
    waiting for the person."""

    def __init__(
        self,
        host: AdminHost,
        client: CardsClient,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._host = host
        self._clock = clock
        self.shown: dict[str, AdminShown] = {}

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
