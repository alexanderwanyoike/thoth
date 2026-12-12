import json
from pathlib import Path

import pytest

from thoth.accounts import Method, ModelInfo, Provider, SignIn, SignInPage, SignInState
from thoth.connectors import Connector, State
from thoth.context import ContextUse
from thoth.conversations import HistoryRead, PanelRead, SavedProjects, WorkspaceLocation
from thoth.engine import FileChange, ModelRef, Past, PastTurn
from thoth.permissions import Answer
from thoth.picker import Entry, Reference
from thoth.programs import (
    BackOutcome,
    ChangesRead,
    Installed,
    PreparedProgram,
    Program,
    ProgramChange,
    ProgramState,
    WentBack,
)
from thoth.proposals import Proposal
from thoth.saved_rules import SavedRule
from thoth.settings import Models
from thoth.skill_rules import SkillInfo
from thoth.status import Status
from thoth.way_in.engine_state import EngineState
from thoth.way_in.wire_value import (
    arguments,
    decode_arguments,
    decode_value,
    encode_value,
)

HOME = Path("/home/tester")
MODEL = ModelRef("provider", "model")
METHOD = Method("secret", "key", "API key")
ENTRY = Entry("file", "/tmp/file", "File", "")
FILE = FileChange("file", "modified", 1, 0, "patch")
PAST = Past("ses_1", "Question", HOME, 1.5)
LOCATION = WorkspaceLocation(HOME, "Home")
PROGRAM = Program(
    "timer", "Timer", "", None, "clock", ("timer",), HOME, Installed.NOT_INSTALLED
)


@pytest.mark.parametrize(
    "value",
    [
        METHOD,
        ModelInfo(MODEL, "Model", 10),
        Provider("provider", "Provider", (METHOD,), False),
        SignIn("provider", "attempt", "https://example.test", "", True),
        SignInPage("sign in", "method"),
        SignInState("complete", ""),
        Connector("wiki", command=("wiki",)),
        State("connected"),
        ContextUse({"questions": 1}, 1),
        HistoryRead([PAST], frozenset({"ses_1"})),
        HistoryRead(
            [PAST],
            frozenset(),
            SavedProjects()
            .created("Timer", HOME / "timer", "2026-12-12T10:00:00+00:00")
            .removed(HOME / "Music"),
        ),
        PanelRead(LOCATION, "main", {"wiki": State("connected")}, None, 10),
        LOCATION,
        FILE,
        MODEL,
        PAST,
        PastTurn("hello", "world", MODEL),
        ENTRY,
        Reference(ENTRY, 0, 4),
        ChangesRead((FILE,), ("gone",), False),
        PreparedProgram(("timer",), HOME, "launch"),
        PROGRAM,
        ProgramChange("timer", ProgramState(busy="building")),
        ProgramState(),
        WentBack(BackOutcome.WENT_BACK, [PastTurn("a", "b", None)]),
        Proposal("review", "review", "body"),
        SavedRule("id", "file", "resource", HOME),
        Models(MODEL, None),
        SkillInfo("skill", "Skill", "", "/built", "body"),
        EngineState(True, "", 7),
        Answer.DENY,
        BackOutcome.FAILED,
        Installed.UP_TO_DATE,
        Status.WAITING,
        {"state": State("connected")},
        ("hello", 1, True),
        frozenset({"one", "two"}),
        [None, "hello", False],
        HOME,
        None,
    ],
)
def test_way_in_values_round_trip_through_json(value) -> None:
    assert decode_value(json.loads(json.dumps(encode_value(value)))) == value


def test_unknown_wire_types_and_invalid_arguments_are_refused() -> None:
    with pytest.raises(ValueError):
        decode_value({"type": "unknown"})
    with pytest.raises(ValueError):
        decode_arguments({"items": []})
    assert decode_arguments(arguments("name", HOME, ("a", "b"))) == [
        "name",
        HOME,
        ("a", "b"),
    ]


def test_wire_records_reject_incorrect_field_types() -> None:
    form = encode_value(Connector("wiki", command=("wiki",)))
    form["fields"]["name"] = 42
    with pytest.raises(ValueError, match="Invalid"):
        decode_value(form)


def test_history_and_lists_use_named_json_forms() -> None:
    assert encode_value([MODEL])["type"] == "list"
    history = encode_value(HistoryRead([PAST], frozenset()))
    assert history["type"] == "history_read"
    assert history["items"][0]["type"] == "history_entry"
