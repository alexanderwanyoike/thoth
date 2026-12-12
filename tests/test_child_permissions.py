from pathlib import Path

import pytest
from osiris.platform import FakeFileSystem, FakeHttpClient

from tests.test_opencode import SESSION, URL, engine, stream
from thoth.engine import Action
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.permissions import Allowed, Answer, Asking, AskThePerson, AutoMode

BASE = f"{URL}/api/session"
HOME = Path("/home/tester")
FOLDER = "/skills/*"


def permission(child: str) -> dict[str, object]:
    return {
        "sessionID": child,
        "id": f"per_{child}",
        "action": "external_directory",
        "resources": [FOLDER],
        "save": [FOLDER],
    }


@pytest.mark.parametrize("auto", [False, True])
def test_only_our_children_ask_in_the_moved_conversation(auto: bool) -> None:
    children = ["first", "second"]
    events = [
        {"type": "permission.asked", "data": permission(child)}
        for child in ["foreign", *children, "first"]
    ]
    http = FakeHttpClient(
        streams={f"{URL}/api/event": stream(*events)},
        replies={
            ("GET", f"{BASE}/{SESSION}"): {
                "data": {"location": {"directory": str(HOME)}}
            },
            ("POST", f"{BASE}/{SESSION}/prompt"): {},
            ("POST", f"{BASE}/{SESSION}/move"): {},
            ("GET", f"{BASE}/foreign"): {"data": {"parentID": "other"}},
            ("GET", f"{BASE}/other"): {"data": {}},
            **{
                ("GET", f"{BASE}/{child}"): {"data": {"parentID": SESSION}}
                for child in children
            },
        },
    )
    adapter = engine(http)
    log = HarnessLog(FakeFileSystem(), HOME / "log")
    harness = Harness(adapter, directory=HOME, policy=lambda: policy)
    policy = AutoMode(harness, log) if auto else AskThePerson(log)
    harness.ask(SESSION, "check")
    harness.move(SESSION, HOME / "project")
    decisions = [harness.handle(event) for event in adapter.events()]
    if auto:
        allowed = Allowed(SESSION, Action.OUTSIDE_FOLDER, (FOLDER,), "")
        assert decisions == [None, allowed, allowed, None]
    else:
        assert decisions == [
            None,
            Asking(
                SESSION, "per_first", Action.OUTSIDE_FOLDER, (FOLDER,), "", (FOLDER,)
            ),
            Asking(
                SESSION, "per_second", Action.OUTSIDE_FOLDER, (FOLDER,), "", (FOLDER,)
            ),
            None,
        ]
        assert not any("/permission/" in url for _, url, _ in http.requests)
        harness.answer(SESSION, "per_first", Answer.DENY, "stay here")
        harness.answer(SESSION, "per_second", Answer.ONCE)
    once = {"decision": "once", "message": ""}
    assert [req for req in http.requests if "/permission/" in req[1]] == [
        (
            "POST",
            f"{BASE}/first/permission/per_first/reply",
            once if auto else {"decision": "reject", "message": "stay here"},
        ),
        ("POST", f"{BASE}/second/permission/per_second/reply", once),
    ]
