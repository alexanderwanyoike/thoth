"""The askpass helper: sudo, run with -A, asks here for the password (ADR 0018).

Installed as /usr/lib/osiris/askpass, which runs thoth.bootstrap.askpass. It
asks the running Harness first, which shows an admin password card in the
Conversation whose command it is; when the Harness leaves it to the helper, it
shows a dialog of its own naming the program that ran sudo. The password is
written to sudo on standard output and nowhere else.

Whom to answer and what to show is decided in the permissions module, where it
is tested; this file only asks and draws.
"""

import os
import sys
from collections.abc import Callable

from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from osiris.platform.processes import Processes

from thoth.permissions import (
    ASK_TIMEOUT,
    BUS_NAME,
    EXPIRED,
    EXPIRED_REASON,
    INTERFACE,
    OBJECT_PATH,
    AdminRequest,
    HarnessAnswer,
    helper_answer,
)
from thoth.ui.admin_card import AdminCard
from thoth.ui.admin_presenter import admin_view


class AdminDialog(Gtk.Window):
    def __init__(
        self,
        request: AdminRequest,
        *,
        asker: str,
        on_answer: Callable[[str | None], None],
    ) -> None:
        super().__init__(
            title="Administrator password", resizable=False, default_width=440
        )
        self._on_answer = on_answer
        self._answered = False
        card = AdminCard(
            admin_view(request, asker=asker),
            on_allow=self._answer,
            on_deny=lambda: self._answer(None),
        )
        for side in ("top", "bottom", "start", "end"):
            card.set_property(f"margin-{side}", 18)
        self.set_child(card)
        self.connect("close-request", self._closed)

    def _answer(self, password: str | None) -> None:
        if self._answered:
            return
        self._answered = True
        self.set_visible(False)
        self._on_answer(password)

    def _closed(self, _window: Gtk.Window) -> bool:
        self._answer(None)
        return False


def ask_harness(request: AdminRequest, prompt: str) -> HarnessAnswer:
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        reply = bus.call_sync(
            BUS_NAME,
    EXPIRED,
    EXPIRED_REASON,
            OBJECT_PATH,
            INTERFACE,
            "Ask",
            GLib.Variant("(ass)", (list(request.command), prompt)),
            GLib.VariantType("(bs)"),
            # A Harness that is not running is not started for this: the
            # helper asks itself instead.
            Gio.DBusCallFlags.NO_AUTO_START,
            ASK_TIMEOUT * 1000,
            None,
        )
    except GLib.Error as error:
        code = Gio.DBusError.get_remote_error(error) or error.message
        if code == EXPIRED:
            print(EXPIRED_REASON, file=sys.stderr)
        return HarnessAnswer(error=code)
    approved, password = reply.unpack()
    return HarnessAnswer(password=password if approved else None)


def ask_person(program: str, request: AdminRequest) -> str | None:
    # Gtk.init_check() succeeds with no display; the display is what counts.
    if not Gtk.init_check() or Gdk.Display.get_default() is None:
        return None
    Adw.init()
    answers: list[str | None] = []
    loop = GLib.MainLoop()

    def answered(password: str | None) -> None:
        answers.append(password)
        loop.quit()

    window = AdminDialog(request, asker=program, on_answer=answered)
    window.present()

    def lapse() -> bool:
        window.close()
        return GLib.SOURCE_REMOVE

    GLib.timeout_add_seconds(ASK_TIMEOUT, lapse)
    loop.run()
    return answers[0] if answers else None


def answer(processes: Processes, prompt: str) -> int:
    """Write the password for sudo, or fail so sudo does not run."""
    password = helper_answer(
        processes,
        os.getpid(),
        ask_harness=lambda request: ask_harness(request, prompt),
        ask_person=ask_person,
    )
    if password is None:
        return 1
    sys.stdout.write(password + "\n")
    sys.stdout.flush()
    return 0
