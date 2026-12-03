"""Thoth's composition root loads GTK at the versions the window needs."""

import subprocess
import sys


def test_the_composition_root_loads_without_a_version_warning() -> None:
    """Each start printed PyGObject's warning that Gdk came without a version.
    A fresh interpreter, as the import is done once per process."""
    code = (
        "import warnings\n"
        "warnings.filterwarnings('error', message='.*without specifying a version')\n"
        "import thoth.bootstrap.main\n"
    )

    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stderr
