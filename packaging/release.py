"""Build a Thoth release and publish it, inside an Arch container.

    python3 packaging/release.py v0.1.0 --bucket osiris-releases

Run as root in archlinux:latest by .github/workflows/release.yml, from a copy
of this repository installed into a virtual environment (with osiris, which
says what a tag must be and in what order a repository is uploaded). The
package is built by packaging/build.py, signed with the key in
PACKAGE_SIGNING_KEY, indexed into the thoth database and published to
thoth/x86_64/ in the bucket through rclone, configured by the RCLONE_CONFIG_R2_*
variables the workflow passes in.
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from osiris.iso.package import SIGNING_KEY
from osiris.iso.release import ReleaseError, publish_order, version_from_tag

import thoth
from thoth import packaging

REPO = Path(__file__).resolve().parent.parent
BUILD_DEPENDS = ("base-devel", "rclone", "gnupg")


def run(*argv: str, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(argv), flush=True)
    subprocess.run(argv, check=True, env=env)


def sign(packages: list[Path], key: str) -> None:
    """Sign each package; pacman fetches its .sig beside it."""
    env = {**os.environ, "GNUPGHOME": tempfile.mkdtemp()}
    subprocess.run(
        ["gpg", "--batch", "--import"], input=key.encode(), env=env, check=True
    )
    for path in packages:
        run(
            "gpg", "--batch", "--yes", "--detach-sign", "--no-armor",
            "--local-user", SIGNING_KEY, str(path), env=env,
        )  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--work", type=Path, default=Path("/work"))
    args = parser.parse_args()
    try:
        version = version_from_tag(args.tag, code_version=thoth.__version__)
    except ReleaseError as error:
        sys.exit(str(error))

    run("pacman", "-Syu", "--noconfirm", "--needed", *BUILD_DEPENDS)
    if subprocess.run(["id", "builder"], capture_output=True).returncode != 0:
        run("useradd", "-m", "builder")
    out = args.work / "package"
    out.mkdir(parents=True, exist_ok=True)
    run("chown", "-R", "builder:builder", str(args.work))
    # makepkg refuses to run as root.
    run(
        "runuser", "-u", "builder", "--", sys.executable,
        str(REPO / "packaging" / "build.py"), "--version", version, "--out", str(out),
    )  # fmt: skip
    built = sorted(out.glob("thoth-*.pkg.tar.zst"))
    built = [path for path in built if "-debug-" not in path.name]
    if len(built) != 1:
        sys.exit(f"expected one package in {out}, found {built}")
    sign(built, os.environ["PACKAGE_SIGNING_KEY"])
    run("repo-add", str(out / f"{packaging.REPOSITORY}.db.tar.gz"), str(built[0]))

    destination = f"r2:{args.bucket}/{packaging.published_folder('x86_64')}/"
    files = [
        path.name
        for path in out.iterdir()
        if path.name.startswith((f"{packaging.NAME}-", f"{packaging.REPOSITORY}."))
        and "-debug-" not in path.name
    ]
    uploads, databases = publish_order(files)
    for name in uploads + databases:
        # The databases are symlinks to their archives; upload what they name.
        run("rclone", "copy", "--copy-links", str(out / name), destination)
    print(f"RELEASED thoth {version} to {destination}", flush=True)


if __name__ == "__main__":
    main()
