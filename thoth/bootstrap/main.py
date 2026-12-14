"""Builds the Screen and starts it. The launcher in apps/harness calls main()."""

import sys

from osiris.platform import (
    FileSystem,
    Identity,
    RealFileSystem,
    SubprocessRunner,
    SystemIdentity,
)
from osiris.themes.terminal import palette

from thoth.bootstrap.login import login_arguments, restart_screen
from thoth.bootstrap.socket_location import runtime_socket
from thoth.bootstrap.upgrade_watch import watched_upgrades as watched_upgrades
from thoth.glib_loop import on_main_loop
from thoth.ui.app import Application
from thoth.ui.cinnamon_extension import CinnamonExtension, session_bus
from thoth.ui.given import Given
from thoth.ui.launcher import GioLauncher
from thoth.ui.look_parts import LookParts
from thoth.ui.sidebar_folds import SidebarFolds
from thoth.way_in.socket_client import SocketClient


def osiris_look_parts() -> LookParts:
    """What the window's look takes from Osiris."""
    # Osiris's GTK helpers ask only for Gtk 4.0 before they import Gdk, so
    # they are imported here, after thoth.ui has set the Gdk version.
    from osiris.apps.theme_scheme import ThemeScheme
    from osiris.apps.user_css import UserCss

    return LookParts(
        user_sheet_priority=UserCss.PRIORITY,
        light_or_dark=ThemeScheme,
        palette=palette,
    )


def build(files: FileSystem, identity: Identity) -> Application:
    from osiris.apps.user_css import UserCss

    home = identity.home
    client = SocketClient(runtime_socket(), on_main_loop, reconnect=True, home=home)
    given = Given(
        home=home,
        folds=SidebarFolds(files, home),
        upgrades=watched_upgrades(files),
        user_css=UserCss(home / ".config" / "gtk-4.0" / "gtk.css"),
        look_parts=osiris_look_parts(),
        launcher=GioLauncher(),
        extension=CinnamonExtension(session_bus),
        client=client,
    )
    application = Application(given)
    application.connect("shutdown", lambda _: client.close())
    return application


def main() -> int:
    arguments = login_arguments(sys.argv, SubprocessRunner(sink=lambda _: None))
    application = build(RealFileSystem(), SystemIdentity())
    result = int(application.run(arguments))
    if application.upgrade_restart.restarting:
        restart_screen(arguments[0])
    return result
