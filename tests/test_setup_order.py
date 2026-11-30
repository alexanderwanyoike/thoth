"""The order of thoth-setup's steps, read from its source: running it writes
into the system's folders."""

from __future__ import annotations

import ast
from pathlib import Path

SETUP = Path(__file__).parent.parent / "provision" / "harness.py"


def steps() -> list[str]:
    """main()'s statements of every kind, in order, but for what it prints."""
    tree = ast.parse(SETUP.read_text(), str(SETUP))
    main = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    sources = [ast.unparse(statement) for statement in main.body]
    return [source for source in sources if not source.startswith("print(")]


def test_setup_marks_its_run_last() -> None:
    assert steps()[-1].startswith("mark_setup(")
