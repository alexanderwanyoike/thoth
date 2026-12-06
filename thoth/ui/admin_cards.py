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
    def refresh(self) -> object: ...

    @property
    def service_reached(self) -> bool: ...

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...


class AdminCards:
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
            self._host.refresh()
        elif isinstance(change, AdminClosed):
            self._close(change.session)

    def _make(self, session: str, request: AdminRequest) -> AdminCard:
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
                card.set_sensitive(False)
                return False
            card.set_expiry(expiry)
            return True

        lapse = GLib.timeout_add_seconds(1, tick)
        self.shown[session] = AdminShown(request, card, lapse)
        return card

    def card(self, request: AdminRequest, *, session: str | None = None) -> Gtk.Widget:
        if session is None:
            return Gtk.Box()
        shown = self.shown.get(session)
        if shown is not None and shown.request != request:
            self._remove(session)
            shown = None
        card = shown.card if shown is not None else self._make(session, request)
        card.set_sensitive(
            self._host.service_reached
            and admin_view(request, clock=self._clock).expiry is not None
        )
        return card

    def answer(self, session: str, password: str | None) -> None:
        self._host.background(
            lambda: self._client.answer_admin(session, password), lambda _: None
        )

    def _remove(self, session: str) -> None:
        shown = self.shown.pop(session, None)
        if shown is not None:
            shown.card.entry.set_text("")
            if GLib.MainContext.default().find_source_by_id(shown.lapse) is not None:
                GLib.source_remove(shown.lapse)

    def clear(self) -> None:
        for session in tuple(self.shown):
            self._remove(session)

    def _close(self, session: str) -> None:
        self._remove(session)
        self._host.refresh()
