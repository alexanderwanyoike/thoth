"""Builds the Screen and starts it. The launcher in apps/harness calls main()."""

import sys

from osiris.platform import FileSystem, Identity, RealFileSystem, SystemIdentity
from osiris.themes.terminal import palette

from thoth.bootstrap.runtime import build_runtime
from thoth.bootstrap.upgrade_watch import watched_upgrades as watched_upgrades
from thoth.conversations.adapters.desktop_notices import DesktopNotices
from thoth.ui.app import Application
from thoth.ui.cinnamon_extension import CinnamonExtension, session_bus
from thoth.ui.given import Given
from thoth.ui.launcher import GioLauncher
from thoth.ui.look_parts import LookParts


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
    runtime = build_runtime(
        files,
        identity,
        DesktopNotices(
            lambda session, notification: application.send_notification(
                session, notification
            ),
            lambda session: application.withdraw_notification(session),
        ),
    )
    given = Given(
        home=home,
        admin_method=runtime.admin.method_call,
        upgrades=watched_upgrades(files),
        user_css=UserCss(home / ".config" / "gtk-4.0" / "gtk.css"),
        look_parts=osiris_look_parts(),
        launcher=GioLauncher(),
        extension=CinnamonExtension(session_bus),
        client=runtime.client,
    )
    application = Application(given)
    return application


def main() -> int:
    return int(build(RealFileSystem(), SystemIdentity()).run(sys.argv))
