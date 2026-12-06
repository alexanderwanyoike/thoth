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
from thoth.bootstrap.socket_location import runtime_socket
from thoth.bootstrap.upgrade_watch import watched_upgrades
from thoth.conversations.adapters.desktop_notices import DesktopNotices
from thoth.permissions import BUS_NAME
from thoth.restart import UPGRADE_POLL, RestartWhenIdle
from thoth.upgraded import Upgraded
from thoth.way_in import Client
from thoth.way_in.screen_subscriptions import Presence
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_path import clear_stale_socket
from thoth.way_in.socket_server import SocketServer


def service_in_use(client: Client) -> bool:
    return client.programs.any_busy() or any(
        talk.busy or talk.waits_for_person for talk in client.screen.live().values()
    )


@dataclass(frozen=True)
class ServiceOptions:
    poll: int = UPGRADE_POLL
    background_busy: Callable[[], bool] = lambda: False
    presence: Presence | None = None


def run_service(
    client: Client,
    path: Path,
    uid: int,
    upgrades: Iterable[Upgraded],
    *,
    options: ServiceOptions = ServiceOptions(),
) -> int:
    loop = GLib.MainLoop()
    dispatch = SocketDispatch(
        client,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=options.presence,
    )
    clear_stale_socket(path, uid)
    server = SocketServer(
        path,
        uid,
        dispatch.call,
        connected=dispatch.connected,
        disconnected=dispatch.disconnected,
    )
    restarting = False

    def restart_now() -> None:
        nonlocal restarting
        restarting = True
        loop.quit()

    restart = RestartWhenIdle(
        upgrades,
        lambda: server.pending() or service_in_use(client) or options.background_busy(),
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
        server.close()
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
