"""A Thoth release: a tag builds the package and publishes it to the [thoth]
pacman repository, apart from Osiris's."""

from __future__ import annotations

import tomllib
from pathlib import Path

import thoth
from thoth import packaging

ROOT = Path(__file__).parent.parent


def test_the_code_says_the_version_the_project_does() -> None:
    """A tag must name the code's own version; the project names it too."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert thoth.__version__ == project["version"]


def test_the_repository_is_published_where_pacman_reads_it() -> None:
    """pacman fills in $arch; the release uploads to the same folder."""
    assert packaging.REPOSITORY == "thoth"
    assert packaging.REPOSITORY_SERVER.endswith("/thoth/$arch")
    assert packaging.published_folder("x86_64") == "thoth/x86_64"


#: What a release's build folder holds once the package is signed and indexed.
BUILT = [
    "PKGBUILD",
    "pkg",
    "root",
    "src",
    "thoth-0.1.0-1-any.pkg.tar.zst",
    "thoth-0.1.0-1-any.pkg.tar.zst.sig",
    "thoth-debug-0.1.0-1-any.pkg.tar.zst",
    "thoth.db",
    "thoth.db.tar.gz",
    "thoth.files",
    "thoth.files.tar.gz",
    "thoth.db.tar.gz.old",
]


def test_a_release_uploads_the_package_then_the_database_and_nothing_else() -> None:
    """The database last, so it never names a package not yet there; no
    debug package, no build tree, no repo-add backup."""
    assert packaging.published_files(BUILT) == [
        "thoth-0.1.0-1-any.pkg.tar.zst",
        "thoth-0.1.0-1-any.pkg.tar.zst.sig",
        "thoth.db",
        "thoth.db.tar.gz",
        "thoth.files",
        "thoth.files.tar.gz",
    ]
