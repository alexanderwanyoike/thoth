"""The module table in docs/ARCHITECTURE.md matches the code, so the doc
cannot drift from the packages and the import contracts."""

import configparser
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def documented_modules() -> set[str]:
    doc = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    table = doc.split("| Module | What it owns |", 1)[1].split("\n\n", 1)[0]
    return set(re.findall(r"^\| `(\w+)` \|", table, re.MULTILINE))


def layered_modules() -> set[str]:
    contracts = configparser.ConfigParser()
    contracts.read(ROOT / ".importlinter")
    layers = contracts["importlinter:contract:layers-in-each-module"]
    return {line.removeprefix("thoth.") for line in layers["containers"].split()}


def test_each_documented_module_is_a_package() -> None:
    missing = {
        name
        for name in documented_modules()
        if not (ROOT / "thoth" / name / "__init__.py").is_file()
    }

    assert not missing


def test_the_import_contracts_hold_the_documented_modules() -> None:
    assert layered_modules() == documented_modules()
