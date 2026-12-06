"""The Screen uses domain data, never the modules' jobs or ports."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "thoth"

DATA = {
    "accounts": {"FEATURED", "ModelInfo", "Provider", "SignIn", "SignInState"},
    "conversations": {
        "AdminClosed",
        "AdminOpened",
        "AnswerRecorded",
        "AskingChange",
        "Change",
        "Conversation",
        "HistoryRead",
        "Notice",
        "NotSent",
        "Opened",
        "Queued",
        "Sent",
        "State",
        "Turn",
        "Waiting",
    },
    "engine": {
        "Action",
        "Choice",
        "FileChange",
        "FormAnswer",
        "FormAsked",
        "FormField",
        "ModelRef",
        "Past",
        "ToolCalled",
    },
    "log": set(),
    "media": {"SUGGESTED_LIMIT"},
    "permissions": {
        "AdminRequest",
        "Answer",
        "Asking",
        "INTERFACE_XML",
        "OBJECT_PATH",
        "minutes_left",
    },
    "programs": {
        "BackOutcome",
        "ChangesRead",
        "Installed",
        "LaunchFailed",
        "NoSuchProgram",
        "PreparedProgram",
        "Program",
        "ProgramChange",
        "ProgramState",
        "WentBack",
    },
    "tools": set(),
    "harness": set(),
}


def module_imports(file: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(file.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            bits = node.module.split(".")
            if len(bits) >= 2 and bits[0] == "thoth" and bits[1] in DATA:
                for alias in node.names:
                    if len(bits) != 2 or alias.name not in DATA[bits[1]]:
                        found.append(
                            f"{file.name}:{node.lineno}: {node.module}.{alias.name}"
                        )
        elif isinstance(node, ast.Import):
            for alias in node.names:
                bits = alias.name.split(".")
                if len(bits) >= 2 and bits[0] == "thoth" and bits[1] in DATA:
                    found.append(f"{file.name}:{node.lineno}: {alias.name}")
    return found


def test_the_window_imports_only_module_data() -> None:
    violations = [
        violation
        for file in (ROOT / "ui").glob("*.py")
        if file.name != "askpass.py"  # The separate sudo helper is not a Screen.
        for violation in module_imports(file)
    ]
    assert not violations, "\n".join(violations)


@pytest.mark.parametrize(
    "statement",
    (
        "from ..conversations import Ask",
        "from thoth import conversations",
        "from .. import conversations",
        "from thoth.way_in import LocalAdmin",
        "import thoth",
        "from thoth.bootstrap import main",
    ),
)
def test_the_contract_rejects_non_data_imports(
    tmp_path, monkeypatch, statement
) -> None:
    monkeypatch.setattr("tests.test_screen_contract.ROOT", tmp_path)
    file = tmp_path / "ui" / "presenter.py"
    file.parent.mkdir()
    file.write_text(statement)
    assert module_imports(file)


def test_the_contract_checks_nested_screen_files(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("tests.test_screen_contract.ROOT", tmp_path)
    file = tmp_path / "ui" / "parts" / "presenter.py"
    file.parent.mkdir(parents=True)
    file.write_text("from thoth.conversations import Ask")
    with pytest.raises(AssertionError):
        test_the_window_imports_only_module_data()
