"""The `thoth` pacman package: what it holds, what it needs, and how it sets
itself up on a machine.

Thoth reaches a machine as Osiris does: as a package, installed by pacman, set
up by a script of its own that a pacman hook runs. The PKGBUILD is bash, and
the project authors no bash, so it is emitted from here, as Osiris's is.
"""

from __future__ import annotations

from pathlib import Path

NAME = "thoth"
URL = "https://github.com/alexanderwanyoike/thoth"

#: The first Osiris release that carries the split, so the oldest Thoth works
#: with. pyproject.toml pins the same Osiris, by the commit of its tag.
OLDEST_OSIRIS = "0.6.0"

#: Where the package puts the tree its setup installs from.
SOURCE_DIR = "/usr/share/thoth/source"

#: Directories of the repository that make up that tree.
PAYLOAD = ("thoth", "apps/harness", "provision")

SETUP = "/usr/bin/thoth-setup"

#: The pacman repository Thoth is published to, apart from Osiris's, on the
#: same bucket and signed with the same key. Each repository has one writer, so
#: a Thoth release and an Osiris release never race on one database.
REPOSITORY = "thoth"
REPOSITORY_SERVER = "https://osiris-downloads.alphaneuron.net/thoth/$arch"


#: Osiris's library, which Thoth's setup and Thoth itself import from.
OSIRIS_LIB = "/usr/share/osiris/lib"

#: Sorts after zz-osiris-setup.hook, so Osiris's library is in place first when
#: both packages change in one transaction, and before snap-pac's
#: zz-snap-pac-post.hook, so its closing snapshot holds what setup did.
HOOK_PATH = "/usr/share/libalpm/hooks/zz-osiris-thoth-setup.hook"

HOOK = f"""[Trigger]
Operation = Install
Operation = Upgrade
Type = Package
Target = {NAME}

[Action]
Description = Setting Thoth up on this system...
When = PostTransaction
Exec = {SETUP}
"""

#: What only Thoth runs on: its Engine (opencode), the parser of its answers,
#: the code view, its tool server's MCP SDK, the canvas terminal and browser,
#: and the decoders GTK plays an answer's videos with: gtk4 brings GStreamer
#: without them; base for Ogg, Theora and Vorbis, good for WebM and MP4
#: files, libav for H.264 inside them.
RUNTIME = (
    "opencode", "python-markdown-it-py", "gtksourceview5", "python-mcp", "vte4",
    "webkitgtk-6.0", "ripgrep",
    # GTK's video plays through GStreamer; these decode WebM and MP4.
    "gst-plugins-base", "gst-plugins-good", "gst-libav",
    # Stills of a video for an Engine that takes no video.
    "ffmpeg",
)  # fmt: skip


def depends() -> list[str]:
    return sorted({f"osiris>={OLDEST_OSIRIS}", *RUNTIME})


def published_folder(arch: str) -> str:
    """The bucket's folder REPOSITORY_SERVER reads for ``arch``."""
    return f"{REPOSITORY}/{arch}"


def published_files(names: list[str]) -> list[str]:
    """Which of a release's build files are uploaded, in order: the package and
    its signature, then the database, so it never names a package not yet
    there. Debug packages, the build tree and repo-add's backups stay behind."""
    ours = [
        name
        for name in names
        if name.startswith((f"{NAME}-", f"{REPOSITORY}."))
        and "-debug-" not in name
        and not name.endswith(".old")
    ]
    packages = sorted(n for n in ours if n.endswith((".pkg.tar.zst", ".sig")))
    databases = sorted(n for n in ours if n not in packages)
    return packages + databases


def setup_launcher(osiris_lib: Path, setup: Path) -> str:
    """thoth-setup: run Thoth's setup once Osiris is set up. On a fresh install
    pacman installs this package before Osiris is set up, so it stops quietly
    and archinstall runs it after osiris-setup."""
    return f"""#!/usr/bin/env python3
import os
import runpy
import sys

if not os.path.isdir({str(osiris_lib / "osiris")!r}):
    print("Osiris is not set up yet; Thoth is set up after it.")
    sys.exit(0)
sys.path.insert(0, {str(osiris_lib)!r})
sys.argv[0] = "thoth-setup"
runpy.run_path({str(setup)!r}, run_name="__main__")
"""


def pkgbuild(version: str, release: int = 1) -> str:
    """The PKGBUILD, as text. `package()` copies a tree staged beside it into
    the package; nothing is fetched or compiled."""
    if "-" in version or not version:
        raise ValueError(f"not a valid pkgver: {version!r}")
    quoted = " ".join(f"'{name}'" for name in depends())
    return (
        "# Generated from thoth/packaging.py. Do not edit.\n"
        f"pkgname={NAME}\n"
        f"pkgver={version}\n"
        f"pkgrel={release}\n"
        "pkgdesc='Thoth: the AI built into Osiris'\n"
        "arch=('any')\n"
        "license=('GPL-3.0-or-later')\n"
        f"url='{URL}'\n"
        f"depends=({quoted})\n"
        "options=('!strip' '!debug')\n"
        "\n"
        "package() {\n"
        '  cp -a "$startdir/root/." "$pkgdir/"\n'
        "}\n"
    )
