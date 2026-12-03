"""Starts a tried Program through GIO, for the programs module's Launcher
port."""

from pathlib import Path

from gi.repository import Gio, GLib

from thoth.programs import LaunchFailed


class GioLauncher:
    def launch(self, argv: list[str], folder: Path) -> None:
        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.NONE)
        launcher.set_cwd(str(folder))
        try:
            launcher.spawnv(argv)
        except GLib.Error as error:
            raise LaunchFailed(error.message) from error
