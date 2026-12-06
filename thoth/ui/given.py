"""The Screen client and the parts local to the window."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gio, GLib

from thoth.ui.launches import Launches
from thoth.ui.look_parts import LookParts
from thoth.ui.placement import Extension
from thoth.ui.upgrade_restart import Upgraded
from thoth.way_in import Client


@dataclass(frozen=True)
class Given:
    home: Path
    #: Local bus registration until the service owns the object.
    admin_method: Callable[
        [
            Gio.DBusConnection,
            str,
            str,
            str,
            str,
            GLib.Variant,
            Gio.DBusMethodInvocation,
        ],
        None,
    ]
    #: What the window restarts after (see thoth/upgrade.py).
    upgrades: tuple[Upgraded, ...]
    #: Osiris's user sheet, kept loaded while the window runs.
    user_css: object
    look_parts: LookParts
    client: Client
    #: Starts a prepared Program on this Screen.
    launcher: Launches
    #: The Cinnamon extension, which places the window.
    extension: Extension
