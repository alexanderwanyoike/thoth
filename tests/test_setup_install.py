"""Setup lays down the thoth package, the window and their system files under
the root it is given, so a test can run it into a folder of its own."""

import shutil
from pathlib import Path
from types import ModuleType

import pytest

from .scripts import ROOT, load


def harness_setup() -> ModuleType:
    return load("provision/harness.py", "harness_setup")


def test_the_package_and_the_window_are_laid_down_under_the_root(
    tmp_path: Path,
) -> None:
    setup = harness_setup()
    repo = tmp_path / "repo"
    shutil.copytree(ROOT / "thoth", repo / "thoth")
    shutil.copytree(ROOT / "apps", repo / "apps")
    (repo / "thoth/__pycache__").mkdir(exist_ok=True)
    (repo / "thoth/__pycache__/compiled.pyc").touch()
    (repo / "thoth/compiled.pyc").touch()

    setup.install(repo, tmp_path)

    package = tmp_path / "usr/share/thoth/lib/thoth"
    assert (package / "__init__.py").read_text() == (
        ROOT / "thoth/__init__.py"
    ).read_text()
    assert not list(package.rglob("__pycache__"))
    assert not list(package.rglob("*.pyc"))
    window = tmp_path / "usr/share/osiris/harness"
    assert (window / "main.py").is_file()
    assert (window / "skins").is_dir()
    assert (window / "LOGOS-NOTICE").is_file()
    for kind, name in (
        ("extensions", "harness-drawer@osiris"),
        ("applets", "harness@osiris"),
    ):
        assert (tmp_path / "usr/share/cinnamon" / kind / name).is_dir()
    icons = tmp_path / "usr/share/icons/hicolor/scalable/apps"
    assert (icons / "osiris-ask-symbolic.svg").is_file()
    assert (icons / "osiris-waiting-symbolic.svg").is_file()
    assert (icons / "osiris-done-symbolic.svg").is_file()


def test_the_launcher_and_its_service_files_are_written_under_the_root(
    tmp_path: Path,
) -> None:
    setup = harness_setup()

    setup.install(ROOT, tmp_path)

    launcher = tmp_path / "usr/bin/osiris-harness"
    assert launcher.read_text() == setup.LAUNCHER
    assert launcher.stat().st_mode & 0o777 == 0o755
    service_launcher = tmp_path / "usr/bin/thoth-service"
    assert service_launcher.stat().st_mode & 0o777 == 0o755
    assert "service.py" in service_launcher.read_text()
    assert (tmp_path / "usr/share/osiris/harness/service.py").is_file()
    service = tmp_path / "usr/share/dbus-1/services/dev.osiris.Harness.service"
    assert service.read_text() == setup.WINDOW_SERVICE
    autostart = tmp_path / "etc/xdg/autostart/osiris-harness.desktop"
    assert autostart.read_text() == setup.AUTOSTART
    assert autostart.stat().st_mode & 0o777 == 0o644


def test_a_second_install_replaces_what_the_first_laid_down(
    tmp_path: Path,
) -> None:
    setup = harness_setup()
    setup.install(ROOT, tmp_path)
    left = tmp_path / "usr/share/thoth/lib/thoth/gone.py"
    left.touch()

    setup.install(ROOT, tmp_path)

    assert not left.exists()


def test_the_admin_scripts_and_their_folders_are_roots_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = harness_setup()
    owned: list[tuple[Path, int, int]] = []
    monkeypatch.setattr(
        setup.os,
        "chown",
        lambda path, uid, gid: owned.append((Path(path), uid, gid)),
    )

    setup.install_admin_scripts(tmp_path)

    helper = tmp_path / setup.HELPER.removeprefix("/")
    agent_sudo = tmp_path / setup.AGENT_SUDO.removeprefix("/")
    assert helper.read_text() == setup.HELPER_SCRIPT
    assert agent_sudo.read_text() == setup.AGENT_SUDO_SCRIPT
    for path in (helper, agent_sudo, helper.parent, agent_sudo.parent):
        assert path.stat().st_mode & 0o777 == 0o755
        assert (path, 0, 0) in owned


def test_a_tree_that_cannot_be_removed_stops_the_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = harness_setup()
    setup.install(ROOT, tmp_path)

    def removal_fails(path: Path, ignore_errors: bool = False) -> None:
        if not ignore_errors:
            raise PermissionError(path)

    monkeypatch.setattr(setup.shutil, "rmtree", removal_fails)

    with pytest.raises(PermissionError):
        setup.install(ROOT, tmp_path)


def test_the_user_unit_and_both_desktop_activation_names_are_installed(tmp_path):
    from configparser import ConfigParser

    setup = harness_setup()
    setup.install(ROOT, tmp_path)
    unit = ConfigParser()
    unit.read(tmp_path / "usr/lib/systemd/user/thoth.service")
    assert unit["Service"]["Type"] == "dbus"
    assert unit["Service"]["BusName"] == "dev.osiris.Harness.Service"
    assert unit["Service"]["ExecStart"] == "/usr/bin/thoth-service"
    assert unit["Service"]["Restart"] == "always"
    assert unit["Service"]["KillMode"] == "process"
    assert (
        "graphical-session.target"
        not in (tmp_path / "usr/lib/systemd/user/thoth.service").read_text()
    )
    service = tmp_path / "usr/share/dbus-1/services"
    background = ConfigParser()
    background.read(service / "dev.osiris.Harness.Service.service")
    assert background["D-BUS Service"]["SystemdService"] == "thoth.service"
    assert background["D-BUS Service"]["Name"] == "dev.osiris.Harness.Service"
    window = ConfigParser()
    window.read(service / "dev.osiris.Harness.service")
    assert window["D-BUS Service"]["Name"] == "dev.osiris.Harness"
    assert (
        window["D-BUS Service"]["Exec"]
        == "/usr/bin/osiris-harness --gapplication-service"
    )
    assert not (service / "dev.osiris.Harness.Screen.service").exists()
    autostart = ConfigParser()
    autostart.read(tmp_path / "etc/xdg/autostart/osiris-harness.desktop")
    assert (
        autostart["Desktop Entry"]["Exec"]
        == "/usr/bin/osiris-harness --login --gapplication-service"
    )
    extension = (
        tmp_path / "usr/share/cinnamon/extensions/harness-drawer@osiris/extension.js"
    )
    assert "dev.osiris.Harness.Screen" not in extension.read_text()
