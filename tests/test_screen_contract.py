"""The Screen uses domain data, never the modules' jobs or ports."""

import ast
from importlib.util import resolve_name
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "thoth"

DATA = {
    "accounts": {
        "FEATURED",
        "ModelInfo",
        "Provider",
        "SignIn",
        "SignInPage",
        "SignInState",
    },
    "conversations": {
        "AdminClosed",
        "AdminOpened",
        "AnswerRecorded",
        "ConversationRefreshed",
        "AskingChange",
        "Change",
        "Conversation",
        "HistoryRead",
        "Notice",
        "NotSent",
        "Opened",
        "Queued",
        "SavedProjects",
        "Sent",
        "State",
        "Turn",
        "Waiting",
    },
    "engine": {
        "Action",
        "Attachment",
        "Choice",
        "FileChange",
        "FormAnswer",
        "FormAsked",
        "FormField",
        "ModelRef",
        "Past",
        "Progress",
        "Question",
        "Task",
        "Text",
        "ToolCalled",
    },
    "log": set(),
    "media": {"SUGGESTED_LIMIT"},
    "permissions": {
        "AdminRequest",
        "Answer",
        "Asking",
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
    "settings": {"Models"},
    "where": {"project_name"},
    "bootstrap": set(),
    "way_in": {
        "AccountsClient",
        "AskingClient",
        "AutoModeClient",
        "BackClient",
        "CardAnswerConflict",
        "CardsClient",
        "Client",
        "ConnectorsClient",
        "EngineClient",
        "EngineState",
        "HistoryClient",
        "MediaClient",
        "PanelRead",
        "ProgramsClient",
        "RulesClient",
        "ScreenClient",
        "SkillsClient",
        "WorkspaceClient",
        "WorkspaceLocation",
    },
}


#: Thoth's pure helpers, which hold no Engine state and run nothing, taken
#: whole; any other package is allowed only for the names DATA lists. A
#: test, not an import-linter contract, as the line runs between names in
#: one package.
PURE = {
    "ui",
    "activity",
    "background",
    "connectors",
    "context",
    "desktop",
    "detail",
    "file_tree",
    "history",
    "loop_work",
    "markdown",
    "model_menu",
    "panels",
    "picker",
    "proposals",
    "rail",
    "restart",
    "review",
    "saved_rules",
    "skill_rules",
    "status",
    "style",
    "titles",
    "upgraded",
    "web",
    "widgets_place",
}


def forbidden(module: str, name: str | None = None) -> bool:
    bits = module.split(".")
    if bits[0] != "thoth":
        return False
    if len(bits) == 1:
        return name is None or name not in PURE | {"__version__"}
    if bits[1] in PURE:
        return False
    if bits[1] not in DATA:
        return True
    return len(bits) != 2 or name not in DATA[bits[1]]


def imported_names(node: ast.AST, package: str) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names if forbidden(alias.name)]
    if isinstance(node, ast.ImportFrom):
        module = resolve_name("." * node.level + (node.module or ""), package)
        return [
            f"{module}.{alias.name}"
            for alias in node.names
            if forbidden(module, alias.name)
        ]
    return []


def module_imports(file: Path) -> list[str]:
    package = ".".join(("thoth", *file.relative_to(ROOT).parts[:-1]))
    return [
        f"{file.relative_to(ROOT)}:{node.lineno}: {name}"
        for node in ast.walk(ast.parse(file.read_text()))
        for name in imported_names(node, package)
    ]


def test_the_window_imports_only_module_data() -> None:
    violations = [
        violation
        for file in (ROOT / "ui").rglob("*.py")
        if file
        != ROOT / "ui" / "askpass.py"  # The separate sudo helper is not a Screen.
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
        "from thoth.engine_config import read",
        "from thoth.where import branch",
        "from thoth.settings import load_models",
        "from thoth.upgrade import mark_setup",
        "import thoth.engine_config",
        "from thoth import engine_config",
        "from .. import engine_config",
        "from thoth import upgrade",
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
