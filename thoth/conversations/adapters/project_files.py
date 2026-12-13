from pathlib import Path

from osiris.platform import CommandRunner


class ProjectFiles:
    """Resolve the selected folder, then skip symlinks within it."""

    def __init__(self, runner: CommandRunner, home: Path) -> None:
        self._runner = runner
        self._home = home.resolve()

    def files(self, folder: Path) -> list[Path]:
        if not folder.is_absolute() or not folder.is_dir():
            return []
        root = folder.resolve()
        if self._home.is_relative_to(root):
            return []
        result = self._runner.run(
            "rg",
            "--no-config",
            "--files",
            "--null",
            "--hidden",
            "--no-require-git",
            "--glob",
            "!.git",
            "--glob",
            "!**/{.venv,__pycache__,node_modules}/**",
            "--",
            str(root),
            check=False,
            quiet=True,
        )
        return sorted(
            Path(name).relative_to(root) for name in result.stdout.split("\0") if name
        )
