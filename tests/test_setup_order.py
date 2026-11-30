"""The order of thoth-setup's steps, read from its source: running it writes
into the system's folders."""

from __future__ import annotations

import ast
from pathlib import Path

SETUP = Path(__file__).parent.parent / "provision" / "harness.py"


def steps() -> list[str]:
    """The functions main() calls as its own statements, in order."""
    tree = ast.parse(SETUP.read_text(), str(SETUP))
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    return [
        node.value.func.id
        for node in main.body
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id != "print"
    ]


def test_setup_marks_its_run_last() -> None:
    """A running Thoth restarts on the mark, so all its code is in place."""
    assert steps()[-1] == "mark_setup"
