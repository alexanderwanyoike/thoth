from pathlib import Path

import pytest
from osiris.platform import SubprocessRunner


@pytest.mark.parametrize("repository", [True, False])
def test_only_project_source_files_are_listed(tmp_path: Path, repository: bool) -> None:
    from thoth.conversations.adapters.project_files import ProjectFiles

    runner = SubprocessRunner()
    folder = tmp_path / "notes"
    folder.mkdir()
    if repository:
        runner.run("git", "init", "-q", str(folder))
    (folder / ".gitignore").write_text("*.log\n!keep.log\nsrc/build/\n")
    for name in [
        "keep.log",
        "skip.log",
        "src/main file.py",
        "src/node_modules/lib/index.js",
        "src/build/output",
        "scripts/build",
        "src/target/parser.py",
        "tools/venv",
        "src/omit.txt",
        ".venv/bin/python",
    ]:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    (folder / "src/.gitignore").write_text("omit.txt\n")
    (tmp_path / "private").touch()
    (folder / "escape").symlink_to(tmp_path)
    (folder / "secret").symlink_to(tmp_path / "private")

    listing = ProjectFiles(runner, tmp_path)
    assert listing.files(folder) == [
        Path(".gitignore"),
        Path("keep.log"),
        Path("scripts/build"),
        Path("src/.gitignore"),
        Path("src/main file.py"),
        Path("src/target/parser.py"),
        Path("tools/venv"),
    ]
    assert listing.files(tmp_path) == []
    assert listing.files(folder / "escape") == []
    assert listing.files(folder / "missing") == []
