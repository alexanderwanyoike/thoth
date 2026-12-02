"""The scorecard: Thoth's numbers, held so a PR can only keep or better them."""

import json
from pathlib import Path

import pytest
from coverage import CoverageData
from osiris.platform.process import FakeRunner, Result

from checks import scorecard


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def baseline(root: Path, numbers: dict[str, float]) -> Path:
    path = root / "scorecard.json"
    path.write_text(json.dumps(numbers))
    return path


def ran(root: Path, name: str, line_numbers: list[int]) -> None:
    """Leave coverage data as if the tests had run these lines of a file."""
    data = CoverageData(basename=str(root / ".coverage"))
    data.add_lines({str(root / name): line_numbers})
    data.write()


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


def methods(names: list[str]) -> str:
    return "".join(f"    def {name}(self) -> None: ...\n" for name in names)


def test_a_class_counts_when_it_has_more_than_20_public_methods(
    tmp_path: Path,
) -> None:
    public = [f"step_{n}" for n in range(20)]
    private = ["_hidden", "_also_hidden", "__init__"]
    write(
        tmp_path,
        "thoth/crowded.py",
        "class Fine:\n"
        + methods(public + private)
        + "\n\nclass Crowded:\n"
        + methods([*public, "one_more"]),
    )

    assert scorecard.CROWDED_CLASSES.read(tmp_path) == 1


def test_a_switched_off_check_without_a_reason_counts(tmp_path: Path) -> None:
    write(
        tmp_path,
        "thoth/quiet.py",
        "import os  # noqa: F401\n"
        "URL = 'x'  # noqa: E501 - a link cannot be split\n"
        'y: int = "a"  # type: ignore[assignment]\n'
        "z = 2  # type: ignore[misc]  # the stub is wrong\n"
        "text = '# noqa: E402 inside a string is not a comment'\n",
    )

    assert scorecard.UNEXPLAINED.read(tmp_path) == 2


def test_each_import_a_contract_ignores_counts(tmp_path: Path) -> None:
    write(
        tmp_path,
        ".importlinter",
        "[importlinter]\n"
        "root_packages =\n    thoth\n\n"
        "[importlinter:contract:one]\n"
        "name = One\ntype = forbidden\n"
        "source_modules =\n    thoth\n"
        "forbidden_modules =\n    gi\n"
        "ignore_imports =\n"
        "    # Why these two are allowed for now.\n"
        "    thoth.a -> gi\n"
        "    thoth.b -> gi\n\n"
        "[importlinter:contract:two]\n"
        "name = Two\ntype = forbidden\n"
        "source_modules =\n    thoth\n"
        "forbidden_modules =\n    subprocess\n"
        "ignore_imports =\n    thoth.c -> subprocess\n",
    )

    assert scorecard.IGNORED_IMPORTS.read(tmp_path) == 3


PYLINT_REPORT = """\
************* Module thoth.a
thoth/a.py:1:0: R0801: Similar lines in 2 files
==thoth.a:[3:12]
==thoth.b:[5:14]
thoth/c.py:1:0: R0801: Similar lines in 3 files
==thoth.c:[1:9]
"""


def test_copied_blocks_are_what_pylint_reports_as_duplicate_code(
    tmp_path: Path,
) -> None:
    write(tmp_path, "thoth/a.py", "")
    runner = FakeRunner(results={"pylint": Result(("pylint",), 8, PYLINT_REPORT)})

    copied = scorecard.copied_blocks(runner).read(tmp_path)

    assert copied == 2
    (argv,) = runner.arguments_to("pylint")
    assert "--enable=duplicate-code" in argv


def test_coverage_may_not_fall(tmp_path: Path) -> None:
    write(
        tmp_path,
        "thoth/half.py",
        "def a():\n    return 1\n\n\ndef b():\n    return 2\n",
    )
    ran(tmp_path, "thoth/half.py", [1, 2, 5])
    saved = baseline(tmp_path, {"coverage (percent)": 80})

    status = scorecard.main([str(tmp_path), str(saved)], measures=(scorecard.COVERAGE,))

    assert scorecard.COVERAGE.read(tmp_path) == 75
    assert status == 1


def test_update_stores_the_numbers_that_got_better(tmp_path: Path) -> None:
    write(tmp_path, "thoth/big.py", lines(401))
    saved = baseline(tmp_path, {"files over 400 lines": 3})

    status = scorecard.main(
        [str(tmp_path), str(saved), "--update"],
        measures=(scorecard.FILES_OVER_400,),
    )

    assert status == 0
    assert json.loads(saved.read_text()) == {"files over 400 lines": 1}


def test_update_stores_nothing_when_a_number_is_worse(tmp_path: Path) -> None:
    write(tmp_path, "thoth/big.py", lines(401))
    saved = baseline(tmp_path, {"files over 400 lines": 0})

    status = scorecard.main(
        [str(tmp_path), str(saved), "--update"],
        measures=(scorecard.FILES_OVER_400,),
    )

    assert status == 1
    assert json.loads(saved.read_text()) == {"files over 400 lines": 0}


def test_coverage_is_counted_in_whole_percent_rounded_down(tmp_path: Path) -> None:
    write(tmp_path, "thoth/thirds.py", "a = 1\nb = 2\nc = 3\n")
    ran(tmp_path, "thoth/thirds.py", [1, 2])

    assert scorecard.COVERAGE.read(tmp_path) == 66


def test_a_pylint_crash_is_an_error_not_zero_copied_blocks(tmp_path: Path) -> None:
    write(tmp_path, "thoth/a.py", "")
    crashed = Result(("pylint",), 1, "thoth/a.py:1:0: F0001: No module named a\n")
    runner = FakeRunner(results={"pylint": crashed})

    with pytest.raises(RuntimeError, match="pylint"):
        scorecard.copied_blocks(runner).read(tmp_path)


def test_a_number_missing_from_the_baseline_is_new_and_update_stores_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "thoth/big.py", lines(401))
    saved = baseline(tmp_path, {})

    status = scorecard.main(
        [str(tmp_path), str(saved), "--update"],
        measures=(scorecard.FILES_OVER_400,),
    )

    assert status == 0
    assert "new" in capsys.readouterr().out
    assert json.loads(saved.read_text()) == {"files over 400 lines": 1}


def test_update_drops_numbers_that_are_no_longer_measured(tmp_path: Path) -> None:
    write(tmp_path, "thoth/small.py", lines(10))
    saved = baseline(tmp_path, {"files over 400 lines": 0, "a retired number": 5})

    scorecard.main(
        [str(tmp_path), str(saved), "--update"],
        measures=(scorecard.FILES_OVER_400,),
    )

    assert json.loads(saved.read_text()) == {"files over 400 lines": 0}


def test_each_number_that_got_worse_is_named_with_both_values(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "thoth/big.py", lines(401))
    saved = baseline(tmp_path, {"files over 400 lines": 0})

    scorecard.main([str(tmp_path), str(saved)], measures=(scorecard.FILES_OVER_400,))

    assert "files over 400 lines got worse: 0 -> 1" in capsys.readouterr().err


def test_missing_coverage_data_says_to_run_the_tests_first(tmp_path: Path) -> None:
    write(tmp_path, "thoth/a.py", "a = 1\n")

    with pytest.raises(RuntimeError, match="run the tests with --cov first"):
        scorecard.COVERAGE.read(tmp_path)


@pytest.mark.parametrize(
    ("line", "count"),
    [
        ("x = 1  # type: ignore[misc]  # noqa: E501\n", 2),
        ("x = 1  # type: ignore  # noqa\n", 2),
        ("import os  # noqa: E501 F401\n", 1),
        ("import os  # NOQA\n", 1),
        ("x = 1  # type: ignore[misc]  # the stub is wrong\n", 0),
        ("x = 1  # a plain comment\n", 0),
        ("import os  # noqa:E501,W291\n", 1),
        ("import os  # noqa: E501 W291 the URL is long\n", 0),
    ],
)
def test_every_switched_off_check_on_a_line_needs_its_own_reason(
    tmp_path: Path, line: str, count: int
) -> None:
    write(tmp_path, "thoth/quiet.py", line)

    assert scorecard.UNEXPLAINED.read(tmp_path) == count


def test_a_file_pylint_cannot_parse_is_an_error(tmp_path: Path) -> None:
    write(tmp_path, "thoth/a.py", "")
    broken = Result(("pylint",), 2, "thoth/a.py:1:0: E0001: syntax-error\n")
    runner = FakeRunner(results={"pylint": broken})

    with pytest.raises(RuntimeError, match="exit code 2"):
        scorecard.copied_blocks(runner).read(tmp_path)


def test_pylint_reads_every_folder_and_the_repositorys_settings(
    tmp_path: Path,
) -> None:
    write(tmp_path, "packaging/build.py", "")
    write(tmp_path, "pyproject.toml", "")
    runner = FakeRunner(results={"pylint": Result(("pylint",), 0, "")})

    scorecard.copied_blocks(runner).read(tmp_path)

    (argv,) = runner.arguments_to("pylint")
    assert "--recursive=y" in argv
    assert f"--rcfile={tmp_path / 'pyproject.toml'}" in argv


def test_a_number_that_got_better_must_be_stored(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "thoth/small.py", lines(10))
    saved = baseline(tmp_path, {"files over 400 lines": 2})

    status = scorecard.main(
        [str(tmp_path), str(saved)], measures=(scorecard.FILES_OVER_400,)
    )

    assert status == 1
    assert "store it with --update" in capsys.readouterr().err


def test_a_new_number_must_be_stored(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, "thoth/small.py", lines(10))
    saved = baseline(tmp_path, {})

    status = scorecard.main(
        [str(tmp_path), str(saved)], measures=(scorecard.FILES_OVER_400,)
    )

    assert status == 1
    assert "store it with --update" in capsys.readouterr().err


RUFF_REPORT = json.dumps(
    [
        {"code": "PLR0912", "filename": "thoth/markdown.py"},
        {"code": "PLR0915", "filename": "thoth/markdown.py"},
        {"code": None, "filename": "thoth/broken.py"},
    ]
)


def test_size_breaches_are_what_ruff_reports_for_the_size_rules(
    tmp_path: Path,
) -> None:
    write(tmp_path, "thoth/a.py", "")
    write(tmp_path, "apps/window.py", "")
    runner = FakeRunner(results={"ruff": Result(("ruff",), 0, RUFF_REPORT)})

    breaches = scorecard.size_breaches(runner).read(tmp_path)

    assert breaches == 2
    (argv,) = runner.arguments_to("ruff")
    assert "--select=PLR0911,PLR0912,PLR0913,PLR0915" in argv
    assert "--exit-zero" in argv
    # Named on the command line, so ruff reads apps/ although it is excluded.
    assert str(tmp_path / "apps") in argv
