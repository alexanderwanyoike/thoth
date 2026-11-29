"""Build the `thoth` package.

    python3 packaging/build.py [--version 0.1.0] [--out build/package]

Run as a normal user: makepkg refuses to run as root. What goes into the
package is described in thoth/packaging.py; this only stages the files and
hands them to makepkg.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import thoth  # noqa: E402
from thoth import packaging  # noqa: E402


def write(path: Path, text: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)


def stage(directory: Path, version: str) -> None:
    """Lay out the package's files under directory/root, and its PKGBUILD."""
    if directory.is_dir():
        shutil.rmtree(directory)
    root = directory / "root"
    source = root / packaging.SOURCE_DIR.lstrip("/")
    for relative in packaging.PAYLOAD:
        shutil.copytree(
            REPO / relative,
            source / relative,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    launcher = packaging.setup_launcher(
        osiris_lib=Path(packaging.OSIRIS_LIB),
        setup=Path(packaging.SOURCE_DIR) / "provision" / "harness.py",
    )
    write(root / packaging.SETUP.lstrip("/"), launcher, 0o755)
    write(root / packaging.HOOK_PATH.lstrip("/"), packaging.HOOK)
    write(directory / "PKGBUILD", packaging.pkgbuild(version))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default=thoth.__version__)
    parser.add_argument("--out", type=Path, default=REPO / "build" / "package")
    args = parser.parse_args()
    if os.geteuid() == 0:
        sys.exit("makepkg refuses to run as root; run this as a normal user")
    stage(args.out, args.version)
    # --nodeps: the build host need not have Osiris installed to package
    # something that depends on it.
    # Here and by this name, whatever a ~/.makepkg.conf says, as the release
    # looks for exactly one thoth-*.pkg.tar.zst in this folder.
    env = {**os.environ, "PKGDEST": str(args.out), "PKGEXT": ".pkg.tar.zst"}
    subprocess.run(
        ["makepkg", "--force", "--nodeps", "--noconfirm"],
        cwd=args.out,
        env=env,
        check=True,
    )


if __name__ == "__main__":
    main()
