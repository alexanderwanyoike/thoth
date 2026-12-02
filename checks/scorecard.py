"""Thoth's numbers, held against a stored baseline so they never get worse.

Run after the tests, from the repository's root:

    python -m checks.scorecard

It prints each number beside the baseline in ``checks/scorecard.json`` and
fails if one is worse. It also fails if one is better or new, until
``--update`` stores the numbers, which it does only when none is worse.
"""

import argparse
import ast
import configparser
import io
import json
import math
import re
import sys
import tokenize
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import coverage
from osiris.platform.process import CommandRunner, SubprocessRunner

#: The folders whose files are Thoth's code, held to the size limits.
CODE_FOLDERS = ("thoth", "apps", "provision", "packaging", "checks")
FILE_LIMIT = 400
PUBLIC_METHOD_LIMIT = 20
#: The bit of pylint's exit code for refactor messages, duplicate-code among
#: them. Any other bit means it did not read every file.
PYLINT_REFACTOR = 8


@dataclass(frozen=True)
class Measure:
    name: str
    read: Callable[[Path], float]
    lower_is_better: bool = True

    def worse(self, before: float, now: float) -> bool:
        return now > before if self.lower_is_better else now < before


def code_folders(root: Path) -> list[Path]:
    return [root / name for name in CODE_FOLDERS if (root / name).is_dir()]


def code_files(root: Path) -> list[Path]:
    return sorted(
        path for folder in code_folders(root) for path in folder.rglob("*.py")
    )


def test_files(root: Path) -> list[Path]:
    return sorted((root / "tests").rglob("*.py"))


def line_counts(root: Path) -> list[int]:
    return [
        len(path.read_text(encoding="utf-8").splitlines()) for path in code_files(root)
    ]


FILES_OVER_400 = Measure(
    "files over 400 lines",
    lambda root: sum(count > FILE_LIMIT for count in line_counts(root)),
)

LARGEST_FILE = Measure(
    "largest file (lines)",
    lambda root: max(line_counts(root), default=0),
)


def public_methods(node: ast.ClassDef) -> int:
    return sum(
        isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef)
        and not item.name.startswith("_")
        for item in node.body
    )


def crowded_classes(root: Path) -> int:
    return sum(
        public_methods(node) > PUBLIC_METHOD_LIMIT
        for path in code_files(root)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ClassDef)
    )


CROWDED_CLASSES = Measure("classes over 20 public methods", crowded_classes)

#: A switched-off check and its codes. The reason is whatever words follow,
#: up to the next switched-off check on the same line.
SWITCHED_OFF = re.compile(
    r"#\s*(?:(?i:noqa)|type:\s*ignore)(?:\[[^\]]*\])?"
    r"(?::?\s*[A-Z]+[0-9]+(?:[\s,]+[A-Z]+[0-9]+)*)?"
)


def unexplained_in(comment: str) -> int:
    markers = list(SWITCHED_OFF.finditer(comment))
    if not markers:
        return 0
    ends = [marker.start() for marker in markers[1:]] + [len(comment)]
    return sum(
        not re.search(r"[A-Za-z]", comment[marker.end() : end])
        for marker, end in zip(markers, ends, strict=True)
    )


def unexplained(source: str) -> int:
    readline = io.StringIO(source).readline
    return sum(
        unexplained_in(token.string)
        for token in tokenize.generate_tokens(readline)
        if token.type == tokenize.COMMENT
    )


UNEXPLAINED = Measure(
    "switched-off checks without a reason",
    lambda root: sum(
        unexplained(path.read_text(encoding="utf-8"))
        for path in [*code_files(root), *test_files(root)]
    ),
)


def ignored_imports(root: Path) -> int:
    contracts = configparser.ConfigParser()
    contracts.read(root / ".importlinter")
    return sum(
        "->" in line
        for name in contracts.sections()
        for line in contracts[name].get("ignore_imports", "").splitlines()
    )


IGNORED_IMPORTS = Measure("imports the contracts ignore", ignored_imports)


def copied_blocks(runner: CommandRunner) -> Measure:
    def read(root: Path) -> float:
        folders = [str(folder) for folder in code_folders(root)]
        settings = root / "pyproject.toml"
        # pylint exits non-zero whenever it reports anything, so the exit code
        # is read as its bit flags rather than checked.
        report = runner.run(
            "pylint",
            "--disable=all",
            "--enable=duplicate-code",
            "--score=n",
            "--recursive=y",
            *([f"--rcfile={settings}"] if settings.exists() else []),
            *folders,
            check=False,
            quiet=True,
        )
        if report.returncode & ~PYLINT_REFACTOR:
            raise RuntimeError(
                f"pylint did not read every file (exit code {report.returncode}).\n"
                f"{report.stdout}"
            )
        return sum(": R0801: " in line for line in report.stdout.splitlines())

    return Measure("copied blocks", read)


#: ruff's rules for the size of a function. The limits are in pyproject.toml.
SIZE_RULES = "PLR0911,PLR0912,PLR0913,PLR0915"


def size_breaches(runner: CommandRunner) -> Measure:
    def read(root: Path) -> float:
        report = runner.run(
            "ruff",
            "check",
            "--no-cache",
            f"--select={SIZE_RULES}",
            "--exit-zero",
            "--output-format=json",
            *[str(folder) for folder in code_folders(root)],
            check=True,
            quiet=True,
        )
        rules = SIZE_RULES.split(",")
        return sum(found["code"] in rules for found in json.loads(report.stdout))

    return Measure("functions over the size limits", read)


def total_coverage(root: Path) -> float:
    if not (root / ".coverage").exists():
        raise RuntimeError("No coverage data, so run the tests with --cov first.")
    config = root / "pyproject.toml"
    measured = coverage.Coverage(
        data_file=str(root / ".coverage"),
        config_file=str(config) if config.exists() else False,
    )
    measured.load()
    # Rounded down to a whole percent, because machines differ by a fraction,
    # which must not fail a PR that changed nothing.
    return math.floor(measured.report(file=io.StringIO()))


COVERAGE = Measure("coverage (percent)", total_coverage, lower_is_better=False)


def every_measure(runner: CommandRunner) -> tuple[Measure, ...]:
    return (
        FILES_OVER_400,
        LARGEST_FILE,
        CROWDED_CLASSES,
        UNEXPLAINED,
        IGNORED_IMPORTS,
        copied_blocks(runner),
        size_breaches(runner),
        COVERAGE,
    )


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", type=Path, default=Path())
    parser.add_argument("baseline", nargs="?", type=Path)
    parser.add_argument(
        "--update", action="store_true", help="store the numbers when none is worse"
    )
    return parser.parse_args(argv)


Verdict = Literal["new", "worse", "better", ""]


def verdict(measure: Measure, was: float | None, value: float) -> Verdict:
    if was is None:
        return "new"
    if measure.worse(was, value):
        return "worse"
    if measure.worse(value, was):
        return "better"
    return ""


def main(
    argv: Sequence[str] | None = None,
    measures: Sequence[Measure] | None = None,
) -> int:
    args = arguments(sys.argv[1:] if argv is None else argv)
    saved = args.baseline or args.root / "checks" / "scorecard.json"
    before: dict[str, float] = json.loads(saved.read_text())
    if measures is None:
        measures = every_measure(SubprocessRunner())
    now = {measure.name: measure.read(args.root) for measure in measures}
    problems = []
    for measure in measures:
        was, value = before.get(measure.name), now[measure.name]
        found = verdict(measure, was, value)
        shown = "-" if was is None else f"{was:g}"
        print(f"{measure.name:<38} {shown:>8} {value:>8g}  {found}")
        if found == "worse":
            problems.append(f"{measure.name} got worse: {shown} -> {value:g}")
        elif found in ("better", "new") and not args.update:
            problems.append(
                f"{measure.name} is {found}: {shown} -> {value:g}; "
                "store it with --update"
            )
    for line in problems:
        print(line, file=sys.stderr)
    if problems:
        return 1
    if args.update:
        saved.write_text(json.dumps(now, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
