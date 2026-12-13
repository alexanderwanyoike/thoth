"""The thoth pacman package: what it holds, what it needs, and how it sets
itself up on a machine."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from thoth import packaging


def test_the_package_is_thoth_at_the_version_given() -> None:
    built = packaging.pkgbuild("0.1.0")
    assert "pkgname=thoth\n" in built
    assert "pkgver=0.1.0\n" in built
    assert "arch=('any')\n" in built
    assert "license=('GPL-3.0-or-later')\n" in built


@pytest.mark.parametrize("version", ["", "0.1.0-rc1"])
def test_a_version_pacman_cannot_read_is_refused(version: str) -> None:
    with pytest.raises(ValueError, match="pkgver"):
        packaging.pkgbuild(version)


def test_thoth_needs_the_osiris_that_carries_the_split() -> None:
    assert f"osiris>={packaging.OLDEST_OSIRIS}" in packaging.depends()


@pytest.mark.parametrize(
    "needed",
    [
        "opencode",
        "ripgrep",
        "python-markdown-it-py",
        "gtksourceview5",
        "python-mcp",
        "vte4",
        "webkitgtk-6.0",
        # GTK's video plays through GStreamer; these decode WebM and MP4.
        "gst-plugins-base",
        "gst-plugins-good",
        "gst-libav",
        # Card 7: stills of a video for an Engine that takes no video.
        "ffmpeg",
    ],
)
def test_what_only_thoth_runs_on_is_its_own_to_depend_on(needed: str) -> None:
    assert needed in packaging.depends()
    assert f"'{needed}'" in packaging.pkgbuild("0.1.0")


def test_setup_runs_on_install_and_upgrade_after_osiris_own() -> None:
    hook = packaging.HOOK
    assert "Operation = Install\n" in hook
    assert "Operation = Upgrade\n" in hook
    assert "Target = thoth\n" in hook
    assert f"Exec = {packaging.SETUP}\n" in hook
    name = Path(packaging.HOOK_PATH).name
    # pacman runs hooks in name order: after Osiris's setup, and before
    # snap-pac's closing snapshot, so that snapshot holds what this did.
    assert "zz-osiris-setup.hook" < name < "zz-snap-pac-post.hook"


def run_setup(tmp_path: Path, osiris_lib: Path) -> subprocess.CompletedProcess[str]:
    """The launcher the package installs, with its paths pointed into tmp."""
    ran = tmp_path / "ran"
    script = tmp_path / "setup.py"
    script.write_text(f"open({str(ran)!r}, 'w').close()\n")
    launcher = packaging.setup_launcher(osiris_lib=osiris_lib, setup=script)
    return subprocess.run(
        [sys.executable, "-c", launcher], capture_output=True, text=True
    )


def test_setup_stops_quietly_before_osiris_is_set_up(tmp_path: Path) -> None:
    """On a fresh install pacman installs the package before Osiris is set
    up; archinstall runs thoth-setup itself once osiris-setup has."""
    done = run_setup(tmp_path, tmp_path / "no-osiris")
    assert done.returncode == 0, done.stderr
    assert not (tmp_path / "ran").exists()
    assert "not set up yet" in done.stdout


def test_setup_runs_once_osiris_is_set_up(tmp_path: Path) -> None:
    lib = tmp_path / "lib"
    (lib / "osiris").mkdir(parents=True)
    done = run_setup(tmp_path, lib)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "ran").exists()


def test_setup_imports_osiris_from_osiris_library(tmp_path: Path) -> None:
    """Osiris installs its library only in /usr/share/osiris/lib, so the
    launcher puts it on the path before the Harness's setup imports osiris."""
    lib = tmp_path / "lib"
    (lib / "osiris").mkdir(parents=True)
    (lib / "osiris" / "__init__.py").write_text("")
    ran = tmp_path / "ran"
    script = tmp_path / "setup.py"
    script.write_text(
        f"import osiris\nopen({str(ran)!r}, 'w').write(osiris.__file__)\n"
    )
    launcher = packaging.setup_launcher(osiris_lib=lib, setup=script)
    done = subprocess.run(
        [sys.executable, "-c", launcher], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    assert ran.read_text() == str(lib / "osiris" / "__init__.py")
