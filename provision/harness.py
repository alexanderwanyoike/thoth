"""Install the Harness bar.

    python3 provision/harness.py [--repo PATH]

Lays down:
    /usr/share/thoth/lib/thoth/             the thoth package
    /usr/share/osiris/harness/              the drawer (Super+A) and its Skins
    /usr/bin/osiris-harness                 launcher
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from osiris.platform import RealFileSystem

from thoth.permissions import (
    AGENT_SUDO,
    AGENT_SUDO_SCRIPT,
    HELPER,
    HELPER_SCRIPT,
)
from thoth.upgrade import mark_setup

HARNESS_DIR = "/usr/share/osiris/harness"
# The thoth package; Osiris's own library is in /usr/share/osiris/lib.
LIB_DIR = "/usr/share/thoth/lib"
LAUNCHER_PATH = "/usr/bin/osiris-harness"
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

# Resident, like the theme switcher, so Super+A only has to signal it and the
# Engine connection is already open. D-Bus starts it if it is not running.
AUTOSTART = """[Desktop Entry]
Type=Application
Name=Osiris
Comment=Keep Osiris ready for Super+A
Exec=/usr/bin/osiris-harness --gapplication-service
NoDisplay=true
X-GNOME-Autostart-enabled=true
"""

SERVICE = """[D-BUS Service]
Name=dev.osiris.Harness
Exec=/usr/bin/osiris-harness --gapplication-service
"""


def write(path: str, text: str, mode: int = 0o644) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)
    os.chmod(path, mode)
    print(f"  {path}")


def under(root: str, path: str) -> str:
    """``path``, an absolute path on the machine, inside ``root``."""
    return os.path.join(root, path.removeprefix("/"))


def install_admin_scripts(root: str) -> None:
    """The helper hands a password to sudo and the agent's sudo picks the
    helper, so both, and the folders they sit in, are root's alone: a file the
    person could change would let anything they run read the password."""
    helper, agent_sudo = under(root, HELPER), under(root, AGENT_SUDO)
    for folder in sorted({os.path.dirname(helper), os.path.dirname(agent_sudo)}):
        os.makedirs(folder, exist_ok=True)
        os.chown(folder, 0, 0)
        os.chmod(folder, 0o755)
    for path, text in ((helper, HELPER_SCRIPT), (agent_sudo, AGENT_SUDO_SCRIPT)):
        write(path, text, 0o755)
        os.chown(path, 0, 0)


def remove_stale_scripts(source: str, target: str) -> None:
    """An older install has scripts that moved away since: the Osiris tools'
    to /usr/share/osiris/tools, the window's into the thoth package."""
    shipped = set(os.listdir(source))
    for name in sorted(os.listdir(target)):
        if name.endswith(".py") and name not in shipped:
            path = os.path.join(target, name)
            os.remove(path)
            print(f"  removed {path}")


def install(repo: str, root: str) -> None:
    """Lay down the thoth package, the window and their system files."""
    print("installing the thoth package")
    package = os.path.join(repo, "thoth")
    if not os.path.isdir(package):
        sys.exit(f"missing {package}")
    lib = under(root, LIB_DIR)
    target = os.path.join(lib, "thoth")
    if os.path.isdir(target):
        shutil.rmtree(target)
    os.makedirs(lib, exist_ok=True)
    shutil.copytree(
        package, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    print(f"  {target}")

    print("installing the Harness bar")
    source = os.path.join(repo, "apps", "harness")
    harness = under(root, HARNESS_DIR)
    os.makedirs(harness, exist_ok=True)
    remove_stale_scripts(source, harness)
    for name in sorted(os.listdir(source)):
        if name.endswith(".py"):
            shutil.copy(os.path.join(source, name), os.path.join(harness, name))
    skins = os.path.join(harness, "skins")
    shutil.rmtree(skins, ignore_errors=True)
    shutil.copytree(os.path.join(source, "skins"), skins)
    print(f"  {skins}")
    write(under(root, LAUNCHER_PATH), LAUNCHER, 0o755)
    write(under(root, "/usr/share/dbus-1/services/dev.osiris.Harness.service"), SERVICE)
    write(under(root, "/etc/xdg/autostart/osiris-harness.desktop"), AUTOSTART)
    for name, kind in ((DRAWER_EXTENSION, "extensions"), (PANEL_BUTTON, "applets")):
        target = under(root, f"/usr/share/cinnamon/{kind}/{name}")
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(os.path.join(source, name), target)
        print(f"  {target}")
    icons = under(root, ICONS)
    os.makedirs(icons, exist_ok=True)
    logos = os.path.join(source, "logos")
    for name in sorted(os.listdir(logos)):
        if name.endswith(".svg"):
            shutil.copy(os.path.join(logos, name), os.path.join(icons, name))
    shutil.copy(os.path.join(logos, "NOTICE"), os.path.join(harness, "LOGOS-NOTICE"))
    print(f"  logos -> {icons}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    args = parser.parse_args()

    install(args.repo, "/")
    run_quietly = [
        "gtk-update-icon-cache",
        "-q",
        "-f",
        "-t",
        "/usr/share/icons/hicolor",
    ]
    subprocess.run(run_quietly, check=False)
    install_admin_scripts("/")
    # Last, so a running Thoth that sees it restarts onto finished code.
    mark_setup(RealFileSystem(), time.time_ns())
    print("HARNESS_INSTALLED")


if __name__ == "__main__":
    main()
