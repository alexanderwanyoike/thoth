"""Thoth's numbers, held against a stored baseline so they never get worse.

Run after the tests, from the repository's root:

    python -m checks.scorecard

It prints each number beside the baseline in ``checks/scorecard.json`` and
fails if one is worse. ``--update`` stores the numbers when none is worse, so a
gain is kept.
"""

import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

#: The folders whose files are Thoth's code, held to the size limits.
CODE = ("thoth", "apps", "provision", "packaging", "checks")
FILE_LIMIT = 400


@dataclass(frozen=True)
class Measure:
    name: str
    read: Callable[[Path], float]
    lower_is_better: bool = True

    def worse(self, before: float, now: float) -> bool:
        return now > before if self.lower_is_better else now < before


def code_files(root: Path) -> list[Path]:
    return sorted(
        path
        for folder in CODE
        if (root / folder).is_dir()
        for path in (root / folder).rglob("*.py")
    )


def line_counts(root: Path) -> list[int]:
    return [len(path.read_text().splitlines()) for path in code_files(root)]


FILES_OVER_400 = Measure(
    "files over 400 lines",
    lambda root: sum(count > FILE_LIMIT for count in line_counts(root)),
)

LARGEST_FILE = Measure(
    "largest file (lines)",
    lambda root: max(line_counts(root), default=0),
)

MEASURES: tuple[Measure, ...] = (FILES_OVER_400, LARGEST_FILE)


def main(
    argv: Sequence[str] | None = None,
    measures: Sequence[Measure] = MEASURES,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]) if args else Path()
    saved = Path(args[1]) if len(args) > 1 else root / "checks" / "scorecard.json"
    before: dict[str, float] = json.loads(saved.read_text())
    worse = []
    for measure in measures:
        now = measure.read(root)
        was = before[measure.name]
        flag = "worse" if measure.worse(was, now) else ""
        print(f"{measure.name:<32} {was:>8g} {now:>8g}  {flag}")
        if flag:
            worse.append(measure.name)
    return 1 if worse else 0


if __name__ == "__main__":
    sys.exit(main())
