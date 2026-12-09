"""Run the Thoth service with no GTK or window."""

import os
import signal
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from threading import Thread

from gi.repository import Gio, GLib, GLibUnix
from osiris.platform import RealFileSystem, SystemIdentity

from thoth.bootstrap.admin_lifecycle import AdminLifecycle
from thoth.bootstrap.desktop_bus import DesktopBus
from thoth.bootstrap.runtime import build_runtime
from thoth.bootstrap.socket_listeners import SocketListeners
from thoth.bootstrap.socket_location import runtime_socket
from thoth.bootstrap.upgrade_watch import watched_upgrades
from thoth.conversations import Conversation
from thoth.conversations.adapters.desktop_notices import DesktopNotices
from thoth.permissions import BUS_NAME
from thoth.restart import UPGRADE_POLL, RestartWhenIdle
from thoth.upgraded import Upgraded
from thoth.way_in import Client
from thoth.way_in.screen_subscriptions import Presence


def service_in_use(client: Client, *, newer_screen: bool = False) -> bool:
    """Whether work holds the service from restarting onto upgraded code.
    Once a newer Screen waits, an approval or form card no longer does: only
    that Screen could answer it, and the Engine asks it again after the
    restart. An admin password card still does, as sudo's helper waits on
    the service itself; it lapses within minutes."""
    return client.programs.any_busy() or any(
        (talk.busy or talk.waits_for_person)
        and not (newer_screen and _only_engine_cards(talk))
        for talk in client.screen.live().values()
    )


def _only_engine_cards(talk: Conversation) -> bool:
    return talk.waits_for_person and talk.turns[-1].admin is None


@dataclass(frozen=True)
class ServiceOptions:
    presence: Presence
    poll: int = UPGRADE_POLL
    background_busy: Callable[[], bool] = lambda: False


def run_service(
    client: Client,
    path: Path,
    uid: int,
    upgrades: Iterable[Upgraded],
    *,
    options: ServiceOptions,
) -> int:
    loop = GLib.MainLoop()
    newer_screen = False

    def newer_screen_waits() -> None:
        nonlocal newer_screen
        newer_screen = True

    listeners = SocketListeners(
        client, path, uid, options.presence, on_newer_screen=newer_screen_waits
    )
    restarting = False

    def restart_now() -> None:
        nonlocal restarting
        restarting = True
        loop.quit()

    restart = RestartWhenIdle(
        upgrades,
        lambda: (
            listeners.pending()
            or service_in_use(client, newer_screen=newer_screen)
            or options.background_busy()
        ),
        restart_now,
    )

    def stop() -> bool:
        loop.quit()
        return False

    sources = [
        GLib.timeout_add_seconds(options.poll, restart.check),
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, stop),
        GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, stop),
    ]
    Thread(target=client.engine.start, daemon=True).start()
    try:
        loop.run()
    finally:
        for source in sources:
            if loop.get_context().find_source_by_id(source) is not None:
                GLib.source_remove(source)
        listeners.close()
    return os.EX_TEMPFAIL if restarting else 0


def main() -> int:
    files, identity = RealFileSystem(), SystemIdentity()
    application = Gio.Application(application_id=BUS_NAME)
    notices = DesktopNotices(
        application.send_notification, application.withdraw_notification
    )
    runtime = build_runtime(files, identity, notices, recover=True)
    desktop = DesktopBus(application, runtime.admin)
    lifecycle = AdminLifecycle(runtime.client, desktop.open)
    try:
        return run_service(
            runtime.client,
            runtime_socket(),
            identity.uid,
            watched_upgrades(files),
            options=ServiceOptions(
                background_busy=runtime.work.busy,
                presence=lambda screen, session, visible: runtime.notices.show(
                    screen, session, visible=visible
                ),
            ),
        )
    finally:
        lifecycle.close()
        desktop.close()
