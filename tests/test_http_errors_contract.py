"""Only an adapter knows that the service behind it speaks HTTP.

import-linter cannot hold this: HttpError comes in through osiris.platform,
which every layer imports for its other ports."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "thoth"


def _names_http_error(node: ast.AST) -> bool:
    if isinstance(node, ast.ImportFrom):
        return any(alias.name == "HttpError" for alias in node.names)
    return isinstance(node, ast.Attribute) and node.attr == "HttpError"


def http_error_imports(source: str) -> list[int]:
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom | ast.Attribute) and _names_http_error(node)
    ]


def test_only_adapters_import_http_errors() -> None:
    violations = [
        f"{file.relative_to(ROOT)}:{line}"
        for file in ROOT.rglob("*.py")
        if "adapters" not in file.relative_to(ROOT).parts
        for line in http_error_imports(file.read_text())
    ]
    assert not violations, "\n".join(violations)


def test_the_check_finds_an_http_error_import_among_others() -> None:
    source = "import json\n\nfrom osiris.platform import HttpClient, HttpError\n"
    assert http_error_imports(source) == [3]


def test_the_check_finds_an_http_error_named_through_its_module() -> None:
    source = "import osiris.platform\n\nosiris.platform.HttpError\n"
    assert http_error_imports(source) == [3]
