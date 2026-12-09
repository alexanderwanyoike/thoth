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
from thoth.way_in import CardAnswerConflict, CardsClient


class AdminHost(Protocol):
    def refresh(self) -> object: ...

    def show_card_problem(self, session: str | None, message: str) -> None: ...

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
            self.focus(change.session)
        elif isinstance(change, AdminClosed):
            self._close(change.session)

    def _make(self, session: str, request: AdminRequest) -> AdminCard:
        card = AdminCard(
            admin_view(request, clock=self._clock),
            on_allow=lambda password: self.answer(session, password, request=request),
            on_deny=lambda: self.answer(session, None, request=request),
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

        # The first time it is drawn on screen, however late, the card takes
        # the keys: in the composer, a typed password would be sent to the
        # model. Redraws leave them where the person put them.
        first: list[int] = []

        def take(_card: Gtk.Widget) -> None:
            # A greyed out card cannot take them yet; a usable draw will.
            if card.entry.grab_focus():
                card.disconnect(first.pop())

        first.append(card.connect("map", take))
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
        if shown is None:
            self._make(session, request)
            shown = self.shown[session]
        shown.card.set_sensitive(self._can_answer(shown))
        return shown.card

    def focus(self, session: str | None) -> bool:
        """Put the keys in the card's password field; whether a card took them."""
        shown = self.shown.get(session) if session is not None else None
        return shown is not None and shown.card.entry.grab_focus()

    def _can_answer(self, shown: AdminShown) -> bool:
        deadline = shown.request.expires_at
        return (
            self._host.service_reached
            and not shown.submitting
            and shown.request.request_id is not None
            and deadline is not None
            and expiry_text(deadline, self._clock) is not None
        )

    def answer(
        self, session: str, password: str | None, *, request: AdminRequest | None = None
    ) -> None:
        shown = self.shown.get(session)
        if (
            shown is None
            or not self._can_answer(shown)
            or (request is not None and shown.request != request)
        ):
            return
        request_id = shown.request.request_id
        assert request_id is not None
        shown.submitting = True
        shown.card.problem.show_message(None)
        shown.card.set_sensitive(False)

        def submit() -> CardAnswerConflict | Exception | None:
            try:
                return self._client.answer_admin(session, password, request_id)
            except Exception as error:
                return error

        def done(error: CardAnswerConflict | Exception | None) -> None:
            if isinstance(error, CardAnswerConflict):
                self._host.show_card_problem(session, error.message)
            elif error is not None and self.shown.get(session) is shown:
                shown.submitting = False
                shown.card.set_sensitive(self._can_answer(shown))
                shown.card.problem.show_message(str(error))

        self._host.background(submit, done)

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
