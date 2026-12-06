"""The Screen uses domain data, never the modules' jobs or ports."""

import ast
from pathlib import Path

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
