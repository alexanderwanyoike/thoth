from pathlib import Path

import pytest
from osiris.platform import FakeFileSystem, FakeHttpClient, HttpError

from tests.test_harness import harness as make_harness
from tests.test_opencode import SESSION, URL, engine, stream
from thoth.conversations import Conversation
from thoth.engine import Action, Finished, Question, Reply, ToolRequested
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.permissions import Allowed, Answer, Asking, AskThePerson, AutoMode
from thoth.way_in.approval import decode_approval, encode_approval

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
    harness.ask(SESSION, Question("check"))
    harness.move(SESSION, HOME / "project")
    decisions = [harness.handle(event) for event in adapter.events()]
    if auto:
        allowed = Allowed(SESSION, Action.OUTSIDE_FOLDER, (FOLDER,), "")
        assert decisions == [None, allowed, allowed, None]
    else:
        assert decisions == [
            None,
            Asking(
                SESSION,
                "per_first",
                Action.OUTSIDE_FOLDER,
                (FOLDER,),
                "",
                (FOLDER,),
                child=True,
            ),
            Asking(
                SESSION,
                "per_second",
                Action.OUTSIDE_FOLDER,
                (FOLDER,),
                "",
                (FOLDER,),
                child=True,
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


def test_reconnect_finds_a_waiting_descendant_even_when_the_parent_is_idle() -> None:
    http = FakeHttpClient(
        replies={
            ("GET", f"{BASE}/active"): {
                "data": {key: {} for key in ("gone", "child", "foreign", "loop")}
            },
            ("GET", f"{BASE}/loop"): {"data": {"parentID": "loop"}},
            ("GET", f"{BASE}/foreign"): {"data": {"parentID": "other"}},
            ("GET", f"{BASE}/other"): {"data": {}},
            ("GET", f"{BASE}/gone"): {"data": {"parentID": SESSION}},
            ("GET", f"{BASE}/gone/permission"): HttpError(404, "gone"),
            ("GET", f"{BASE}/child"): {"data": {"parentID": "middle"}},
            ("GET", f"{BASE}/middle"): {"data": {"parentID": SESSION}},
            ("GET", f"{BASE}/{SESSION}"): {"data": {"metadata": {"osiris": "harness"}}},
            ("GET", f"{BASE}/{SESSION}/form"): {"data": []},
            ("GET", f"{BASE}/{SESSION}/permission"): {"data": []},
            ("GET", f"{BASE}/child/permission"): {"data": [permission("child")]},
        }
    )
    adapter = engine(http)
    assert adapter.active_sessions() == {SESSION}
    assert adapter.waiting(SESSION) == [
        ToolRequested(
            SESSION,
            "per_child",
            Action.OUTSIDE_FOLDER,
            (FOLDER,),
            "",
            (FOLDER,),
            "child",
        )
    ]
    assert not any("foreign/permission" in url for _, url, _ in http.requests)


def test_child_card_remains_answerable_after_the_parent_finishes() -> None:
    subject, backend, _ = make_harness()
    session, _ = subject.ask(None, Question("check"))
    talk = Conversation(session=session)
    first = talk.asked("check")
    request = ToolRequested(
        session, "per_child", Action.OUTSIDE_FOLDER, (FOLDER,), reply_session="child"
    )
    card = subject.handle(request)
    assert isinstance(card, Asking)
    talk.apply(decode_approval(encode_approval(card)))
    ended = subject.handle(Finished(session))
    assert isinstance(ended, Finished)
    talk.apply(ended)
    assert not talk.busy
    assert first.asking == card and first.held is not None
    assert subject.restore_waiting(request) is None

    latest = talk.asked("what happened?")
    assert first.asking is None and first.held is None
    assert latest.asking == card and latest.held is not None
    decision = subject.answer(session, card.request, Answer.ONCE)
    assert isinstance(decision, Allowed)
    talk.apply(decision)
    assert not talk.waits_for_person
    assert backend.replies == [("child", "per_child", Reply.ONCE, "")]
