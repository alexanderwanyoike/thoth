"""Install the Harness bar.

    python3 provision/harness.py [--repo PATH]

Lays down:
    /usr/share/thoth/lib/thoth/             the thoth package
    /usr/share/osiris/harness/              the drawer (Super+A) and its Skins
    /usr/bin/osiris-harness                 launcher
    /usr/bin/thoth-service                  headless service command
    /usr/lib/systemd/user/thoth.service      user service unit
    /usr/share/dbus-1/services/             D-Bus activation
    /etc/xdg/autostart/osiris-harness.desktop
    /usr/share/cinnamon/extensions/harness-drawer@osiris   placement and slide
    /usr/share/cinnamon/applets/harness@osiris             the panel button
    /usr/share/icons/hicolor/scalable/apps/osiris-provider-*  Provider logos
    /usr/share/icons/hicolor/scalable/apps/osiris-maker-*     model makers' logos
    /usr/lib/osiris/askpass                 the askpass helper (ADR 0018)
    /usr/lib/osiris/agent-bin/sudo          the agent's sudo
    /usr/share/thoth/setup-ran              the mark a running Thoth restarts on

The bar imports the osiris package that Osiris's own setup installs into
/usr/share/osiris/lib, so it runs after that. The Engine, opencode, is a
package dependency (thoth/packaging.py), not installed here.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from osiris.platform import RealFileSystem

from thoth.desktop import SCREEN_BUS
from thoth.permissions import (
    AGENT_SUDO,
    AGENT_SUDO_SCRIPT,
    BUS_NAME,
    HELPER,
    HELPER_SCRIPT,
)
from thoth.upgrade import mark_setup

HARNESS_DIR = "/usr/share/osiris/harness"
# The thoth package; Osiris's own library is in /usr/share/osiris/lib.
LIB_DIR = "/usr/share/thoth/lib"
LAUNCHER_PATH = "/usr/bin/osiris-harness"
THOTH_SERVICE = "/usr/bin/thoth-service"
THOTH_UNIT = "/usr/lib/systemd/user/thoth.service"
# Enabled by Osiris's Cinnamon setup, under these names.
DRAWER_EXTENSION = "harness-drawer@osiris"
PANEL_BUTTON = "harness@osiris"
ICONS = "/usr/share/icons/hicolor/scalable/apps"

LAUNCHER = """#!/usr/bin/env python3
import runpy
import sys

sys.argv[0] = "osiris-harness"
runpy.run_path("/usr/share/osiris/harness/main.py", run_name="__main__")
"""

THOTH_SERVICE_LAUNCHER = """#!/usr/bin/env python3
import runpy
import sys

sys.argv[0] = "thoth-service"
runpy.run_path("/usr/share/osiris/harness/service.py", run_name="__main__")
"""

# Cinnamon starts this entry, not graphical-session.target.
AUTOSTART = """[Desktop Entry]
Type=Application
Name=Osiris
Comment=Keep Osiris ready for Super+A
Exec=/usr/bin/osiris-harness --login --gapplication-service
NoDisplay=true
X-GNOME-Autostart-enabled=true
"""

UNIT = f"""[Unit]
Description=Thoth background service

[Service]
Type=dbus
BusName={BUS_NAME}
ExecStart={THOTH_SERVICE}
Restart=on-failure
RestartSec=3
TimeoutStartSec=15
# The independent Engine must survive a restart of its Thoth client.
KillMode=process
"""

SERVICE = f"""[D-BUS Service]
Name={BUS_NAME}
Exec=/usr/bin/systemctl --user start thoth.service
SystemdService=thoth.service
"""

SCREEN_SERVICE = f"""[D-BUS Service]
Name={SCREEN_BUS}
Exec={LAUNCHER_PATH} --gapplication-service
"""


def write(path: Path, text: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)
    print(f"  {path}")


def under(root: Path, path: str) -> Path:
    """``path``, an absolute path on the machine, inside ``root``."""
    return root / path.removeprefix("/")


def install_admin_scripts(root: Path) -> None:
    """The helper hands a password to sudo and the agent's sudo picks the
    helper, so both, and the folders they sit in, are root's alone: a file the
    person could change would let anything they run read the password."""
    helper, agent_sudo = under(root, HELPER), under(root, AGENT_SUDO)
    for folder in sorted({helper.parent, agent_sudo.parent}):
        folder.mkdir(parents=True, exist_ok=True)
        os.chown(folder, 0, 0)
        folder.chmod(0o755)
    for path, text in ((helper, HELPER_SCRIPT), (agent_sudo, AGENT_SUDO_SCRIPT)):
        write(path, text, 0o755)
        os.chown(path, 0, 0)


def remove_stale_scripts(source: Path, target: Path) -> None:
    """An older install has scripts that moved away since: the Osiris tools'
    to /usr/share/osiris/tools, the window's into the thoth package."""
    shipped = {path.name for path in source.iterdir()}
    for path in sorted(target.iterdir()):
        if path.suffix == ".py" and path.name not in shipped:
            path.unlink()
            print(f"  removed {path}")


def copy_tree(source: Path, target: Path) -> None:
    """Replace ``target`` with a copy of ``source``."""
    if target.is_dir():
        shutil.rmtree(target)
    shutil.copytree(
        source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    print(f"  {target}")


def copy_files(source: Path, suffix: str, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.glob(f"*{suffix}")):
        shutil.copy(path, target / path.name)


def install(repo: Path, root: Path) -> None:
    """Lay down the thoth package, the window and their system files."""
    print("installing the thoth package")
    package = repo / "thoth"
    if not package.is_dir():
        sys.exit(f"missing {package}")
    copy_tree(package, under(root, LIB_DIR) / "thoth")

    print("installing the Harness bar")
    source = repo / "apps" / "harness"
    harness = under(root, HARNESS_DIR)
    harness.mkdir(parents=True, exist_ok=True)
    remove_stale_scripts(source, harness)
    copy_files(source, ".py", harness)
    copy_tree(source / "skins", harness / "skins")
    write(under(root, LAUNCHER_PATH), LAUNCHER, 0o755)
    write(under(root, THOTH_SERVICE), THOTH_SERVICE_LAUNCHER, 0o755)
    write(under(root, THOTH_UNIT), UNIT)
    write(under(root, f"/usr/share/dbus-1/services/{BUS_NAME}.service"), SERVICE)
    write(
        under(root, f"/usr/share/dbus-1/services/{SCREEN_BUS}.service"), SCREEN_SERVICE
    )
    write(under(root, "/etc/xdg/autostart/osiris-harness.desktop"), AUTOSTART)
    for name, kind in ((DRAWER_EXTENSION, "extensions"), (PANEL_BUTTON, "applets")):
        copy_tree(source / name, under(root, f"/usr/share/cinnamon/{kind}/{name}"))
    icons = under(root, ICONS)
    copy_files(source / "logos", ".svg", icons)
    shutil.copy(source / "logos" / "NOTICE", harness / "LOGOS-NOTICE")
    print(f"  logos -> {icons}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo", type=Path, default=Path(__file__).resolve().parents[1]
    )
    args = parser.parse_args()

    install(args.repo, Path("/"))
    run_quietly = [
        "gtk-update-icon-cache",
        "-q",
        "-f",
        "-t",
        "/usr/share/icons/hicolor",
    ]
    subprocess.run(run_quietly, check=False)
    install_admin_scripts(Path("/"))
    # Last, so a running Thoth that sees it restarts onto finished code.
    mark_setup(RealFileSystem(), time.time_ns())
    print("HARNESS_INSTALLED")


if __name__ == "__main__":
    main()
