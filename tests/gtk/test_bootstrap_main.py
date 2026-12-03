"""Thoth's composition root loads GTK at the versions the window needs."""

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_the_composition_root_loads_without_a_version_warning() -> None:
    """Thoth starts with no PyGObject warning that a library has no version.
    The test uses a new interpreter, because Python imports a module only
    once in each process."""
    code = (
        "import warnings\n"
        "import gi\n"
        "warnings.simplefilter('error', gi.PyGIWarning)\n"
        "import thoth.bootstrap.main\n"
    )

    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
