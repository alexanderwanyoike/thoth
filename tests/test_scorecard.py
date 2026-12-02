"""The scorecard: Thoth's numbers, held so a PR can only keep or better them."""

import json
from pathlib import Path

import pytest

from checks import scorecard


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def baseline(root: Path, numbers: dict[str, float]) -> Path:
    path = root / "scorecard.json"
    path.write_text(json.dumps(numbers))
    return path


def lines(count: int) -> str:
    return "x = 1\n" * count


def test_a_file_past_400_lines_fails_when_the_baseline_had_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "thoth/big.py", lines(401))
    saved = baseline(tmp_path, {"files over 400 lines": 0})

    status = scorecard.main(
        [str(tmp_path), str(saved)], measures=(scorecard.FILES_OVER_400,)
    )

    assert status == 1
    assert "files over 400 lines" in capsys.readouterr().out


def test_the_largest_file_may_not_grow(tmp_path: Path) -> None:
    write(tmp_path, "apps/window.py", lines(120))
    write(tmp_path, "thoth/small.py", lines(10))
    saved = baseline(tmp_path, {"largest file (lines)": 100})

    status = scorecard.main(
        [str(tmp_path), str(saved)], measures=(scorecard.LARGEST_FILE,)
    )

    assert status == 1
