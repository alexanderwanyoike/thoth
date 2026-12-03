"""The modules in docs/ARCHITECTURE.md match the code, so the doc cannot
drift from the packages and the import contracts."""

import configparser
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")


def contracts() -> configparser.ConfigParser:
    parsed = configparser.ConfigParser()
    parsed.read(ROOT / ".importlinter")
    return parsed


def documented_modules() -> set[str]:
    table = DOC.split("| Module | What it owns |", 1)[1].split("\n\n", 1)[0]
    return set(re.findall(r"^\| `(\w+)` \|", table, re.MULTILINE))


def documented_order() -> list[str]:
    after = DOC.split("`|` marks modules that may not use each other.", 1)[1]
    block = after.split("```", 2)[1]
    return [line.strip() for line in block.splitlines() if line.strip()]


def layered_modules() -> set[str]:
    found = contracts()
    return {
        line.removeprefix("thoth.")
        for name in found.sections()
        if name.startswith("importlinter:contract:layers-in-")
        for line in found[name]["containers"].split()
    }


def ordered_modules() -> list[str]:
    found = contracts()
    order = found["importlinter:contract:module-order"]["layers"]
    return [line.strip() for line in order.splitlines() if line.strip()]


def test_the_doc_lists_modules() -> None:
    assert documented_modules()


def test_each_documented_module_is_a_package() -> None:
    missing = {
        name
        for name in documented_modules()
        if not (ROOT / "thoth" / name / "__init__.py").is_file()
    }

    assert not missing


def test_the_layers_contracts_hold_the_documented_modules() -> None:
    assert layered_modules() == documented_modules()


def test_the_module_order_matches_the_doc() -> None:
    assert ordered_modules() == documented_order()
    named = {name.strip() for row in ordered_modules() for name in row.split("|")}
    assert named == documented_modules()


def test_each_documented_module_is_reached_only_through_its_api() -> None:
    found = contracts()
    for name in documented_modules():
        contract = found[f"importlinter:contract:{name}-is-used-through-its-api"]
        assert contract["protected_modules"].split() == [f"thoth.{name}.*"]
        assert set(contract["allowed_importers"].split()) == {
            f"thoth.{name}",
            "thoth.bootstrap",
        }


def test_no_documented_module_passes_on_its_adapters() -> None:
    found = contracts()["importlinter:contract:only-bootstrap-builds-adapters"]
    guarded = {line.removeprefix("thoth.") for line in found["source_modules"].split()}

    assert guarded == documented_modules()
