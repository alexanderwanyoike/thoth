import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from tests.gtk.test_socket_transport import pump_until
from tests.test_wire_values import (
    ENTRY,
    FILE,
    HOME,
    LOCATION,
    METHOD,
    MODEL,
    PAST,
    PROGRAM,
)
from thoth.accounts import ModelInfo, Provider, SignIn, SignInState
from thoth.connectors import Connector, State
from thoth.conversations import Attachment, Conversation, HistoryRead, PanelRead
from thoth.engine import PastTurn
from thoth.glib_loop import on_main_loop
from thoth.programs import (
    BackOutcome,
    ChangesRead,
    PreparedProgram,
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
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.remote_error import RemoteError
from thoth.way_in.socket_client import SocketClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer
from thoth.way_in.wire_value import arguments

SIGN_IN = SignIn("provider", "attempt", "https://example.test", "", True)
PROPOSAL = Proposal("review", "Review", "body")
RULE = SavedRule("id", "file", "resource", HOME)
CONNECTOR = Connector("wiki", url="https://example.test")
SETTINGS = Models(MODEL, None)
KEPT = Attachment("a1", "image/png", "shot.png", HOME / "a1", 2048)

CASES = [
    ("accounts", "providers", (), [Provider("provider", "Provider", (METHOD,), False)]),
    ("accounts", "connect_key", ("provider", "test-key"), None),
    ("accounts", "start_sign_in", ("provider", "method"), SIGN_IN),
    ("accounts", "sign_in_state", ("provider", "attempt"), SignInState("complete", "")),
    ("accounts", "finish_sign_in", ("provider", "attempt", None), None),
    ("accounts", "connector_sign_in", ("wiki",), SIGN_IN),
    ("accounts", "models", (), [ModelInfo(MODEL, "Model", 100)]),
    ("accounts", "settings", (), SETTINGS),
    ("accounts", "choose_model", ("ses_1", MODEL), SETTINGS),
    ("media", "connected", (), True),
    ("media", "save_key", ("test-key",), None),
    ("media", "remove_key", (), None),
    ("media", "limit", (), 3),
    ("media", "set_limit", (4,), None),
    ("programs", "state", ("timer",), ProgramState()),
    ("programs", "any_busy", (), False),
    (
        "programs",
        "try_program",
        ("timer",),
        PreparedProgram(("timer",), HOME, "launch"),
    ),
    ("programs", "launched", ("timer", "launch", None), True),
    ("programs", "install", ("timer",), None),
    ("programs", "fix", ("timer", "Timer"), "fix"),
    ("programs", "read", ((("timer", "abc"),),), ChangesRead((FILE,), (), False)),
    (
        "skills",
        "skills",
        (HOME,),
        [SkillInfo("id", "Skill", "", "/builtin/id", "body")],
    ),
    ("skills", "choice", ("id",), "ask"),
    ("skills", "offered", (HOME,), [ENTRY]),
    ("skills", "choose", ("id", "off"), True),
    ("skills", "origin", ("path", HOME), "Yours"),
    ("skills", "keep", (PROPOSAL,), None),
    ("skills", "decline", (PROPOSAL,), None),
    ("skills", "decided", ("id",), False),
    ("connectors", "read", (), [CONNECTOR]),
    ("connectors", "save", (CONNECTOR,), True),
    ("connectors", "remove", ("wiki",), True),
    ("connectors", "states", (HOME,), {"wiki": State("connected")}),
    ("connectors", "offered", (HOME,), [ENTRY]),
    ("rules", "rules", (), [RULE]),
    ("rules", "remove", (RULE,), None),
    ("attachments", "keep", (HOME / "shot.png", "shot.png"), KEPT),
    ("auto_mode", "enabled", (), True),
    ("auto_mode", "set", (False,), None),
    ("workspace", "location", ("ses_1", HOME), LOCATION),
    ("workspace", "panel", ("ses_1", HOME), PanelRead(LOCATION, "main", {}, None, 0)),
    ("workspace", "canvas", ("ses_1", HOME), [(PROGRAM, [HOME / "file"])]),
    ("workspace", "programs", (), [PROGRAM]),
    ("workspace", "files", ("timer",), [HOME / "file"]),
    ("workspace", "label_of", ("timer",), "Timer"),
    ("cards", "answer_admin", ("ses_1", "fake-password", "admin-id"), None),
    ("cards", "expire_admin", ("ses_1",), True),
    ("cards", "restore_waiting", ("ses_1",), None),
    ("screen", "show", ("ses_1", True), True),
    ("screen", "unread", (), frozenset({"ses_1"})),
]


class Area:
    def __init__(self, name, calls):
        self.name = name
        self.calls = calls
        self.subscribers = []

    def subscribe(self, *subscribers):
        self.subscribers.extend(subscribers)

    def __getattr__(self, method):
        def run(*args, **kwargs):
            values = (*args, *kwargs.values())
            self.calls.append((self.name, method, values))
            return next(
                result
                for area, name, _args, result in CASES
                if (area, name) == (self.name, method)
            )

        return run


def fake_service():
    calls = []
    areas = {area: Area(area, calls) for area, *_ in CASES}
    areas["accounts"].media = areas.pop("media")
    talk = Conversation(session="ses_1", folder=HOME)
    talk.asked("hello")
    engine_reports = []
    service = SimpleNamespace(
        **areas,
        engine=SimpleNamespace(
            state=lambda: EngineState(True, "", 7),
            subscribe=lambda *jobs: engine_reports.extend(jobs),
            subscribers=engine_reports,
        ),
        subscribe_changes=lambda *_: None,
        subscribe_asking=lambda *_: None,
        load_history=lambda: HistoryRead([PAST], frozenset()),
        history_statuses=lambda: {"ses_1": Status.WORKING},
        conversation=lambda _: talk,
        open_past=lambda _: talk,
        archive=lambda _: None,
        delete=lambda _: None,
        create_project=lambda *args: calls.append(("history", "create_project", args)),
        remove_project=lambda *args: calls.append(("history", "remove_project", args)),
        go_back=lambda *_: WentBack(BackOutcome.WENT_BACK, [PastTurn("a", "b", None)]),
        take_back=lambda *_: None,
        stop=lambda _: None,
    )
    service.screen.live = lambda: {"ses_1": talk}
    return service, calls


def assert_request_errors(call, client):
    with pytest.raises(RemoteError) as unknown:
        call(client._rpc.call, "not a method", arguments())
    assert unknown.value.code == -32601
    with pytest.raises(RemoteError) as invalid:
        call(client._rpc.call, "accounts.connect_key", arguments(123, "test-key"))
    assert invalid.value.code == -32602


def test_all_area_calls_cross_the_socket_through_the_client(tmp_path) -> None:
    from thoth.permissions import AdminRequest

    service, calls = fake_service()
    service.conversation("ses_1").needs_password(
        AdminRequest(("test",), request_id="admin-id")
    )
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    client = SocketClient(path, on_main_loop, home=tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def call(work, *args, **kwargs):
                result = worker.submit(work, *args, **kwargs)
                assert pump_until(result.done)
                return result.result()

            call(client.engine.start)
            assert pump_until(lambda: client.engine.state().connected)
            for area, method, args, expected in CASES:
                group = (
                    client.accounts.media if area == "media" else getattr(client, area)
                )
                work = getattr(group, method)
                if (area, method) == ("auto_mode", "set"):
                    actual = call(work, on=args[0])
                elif (area, method) == ("screen", "show"):
                    actual = call(work, args[0], visible=args[1])
                else:
                    actual = call(work, *args)
                assert actual == expected, (area, method)
                assert calls[-1] == (area, method, args)
            assert call(client.load_history).pasts == [PAST]
            raw = call(client._rpc.call, "history.load_history", arguments())
            assert raw["items"][0]["status"] == Status.WORKING.value
            assert call(client.history_statuses) == {"ses_1": Status.WORKING}
            talk = call(client.open_past, "ses_1")
            assert call(client.screen.live)["ses_1"] is talk
            assert call(client.conversation, "ses_1") is talk
            assert (
                call(client.go_back, "ses_1", "msg", 1).outcome is BackOutcome.WENT_BACK
            )
            call(client.archive, "ses_1")
            call(client.delete, "ses_1")
            changed = []
            client.programs.subscribe(changed.append)
            service.programs.subscribers[0](
                ProgramChange("timer", ProgramState(busy="build"))
            )
            assert pump_until(lambda: bool(changed))
            assert changed == [ProgramChange("timer", ProgramState(busy="build"))]
            engine_changes = []
            client.engine.subscribe(engine_changes.append)
            service.engine.subscribers[0](EngineState(False, "lost", None))
            assert pump_until(lambda: bool(engine_changes))
            assert client.engine.state() == EngineState(False, "lost", None)
            assert_request_errors(call, client)
    finally:
        client.close()
        server.close()


def test_projects_are_created_and_removed_across_the_socket(tmp_path) -> None:
    service, calls = fake_service()
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    client = SocketClient(path, on_main_loop, home=tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def call(work, *args):
                result = worker.submit(work, *args)
                assert pump_until(result.done)
                return result.result()

            call(client.engine.start)
            call(client.create_project, "Timer", "/home/tester/timer")
            call(client.remove_project, "/home/tester/Music")
            assert calls[-2:] == [
                ("history", "create_project", ("Timer", "/home/tester/timer")),
                ("history", "remove_project", ("/home/tester/Music",)),
            ]
    finally:
        client.close()
        server.close()


def test_service_presence_and_snapshot_encoding_run_on_the_owner_loop(tmp_path) -> None:
    from threading import get_ident

    service, _calls = fake_service()
    owner = get_ident()
    seen = []
    original_show = service.screen.show
    original_read = service.conversation

    def show(*args, **kwargs):
        seen.append(get_ident())
        return original_show(*args, **kwargs)

    def read(*args):
        seen.append(get_ident())
        return original_read(*args)

    service.screen.show = show
    service.conversation = read
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    client = SocketClient(path, on_main_loop, home=tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            opened = worker.submit(client.engine.start)
            assert pump_until(opened.done)
            opened.result()
            shown = worker.submit(client.screen.show, "ses_1", visible=True)
            assert pump_until(shown.done)
            assert shown.result()
            read = worker.submit(client.conversation, "ses_1")
            assert pump_until(read.done)
            assert read.result().session == "ses_1"
            assert seen == [owner, owner]
    finally:
        client.close()
        server.close()


def test_remote_catalog_missing_program_preserves_the_typed_failure(tmp_path) -> None:
    from thoth.programs import NoSuchProgram

    service, _calls = fake_service()

    def missing(_name):
        raise NoSuchProgram("gone")

    service.workspace.files = missing
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    client = SocketClient(path, on_main_loop, home=tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            opened = worker.submit(client.engine.start)
            assert pump_until(opened.done)
            opened.result()
            failed = worker.submit(client.workspace.files, "gone")
            assert pump_until(failed.done)
            with pytest.raises(NoSuchProgram, match="gone"):
                failed.result()
    finally:
        client.close()
        server.close()


@contextmanager
def box_client(tmp_path, service):
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(service, lambda *_: None, presence=lambda *_: False)
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    client = SocketClient(path, on_main_loop, home=tmp_path)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def call(work, *args):
                result = worker.submit(work, *args)
                assert pump_until(result.done)
                return result.result()

            call(client.engine.start)
            yield client, call
    finally:
        client.close()
        server.close()


def test_a_refused_attachment_raises_the_same_error_through_the_socket(
    tmp_path,
) -> None:
    """The window catches the port's ValueError to show the reason; over the
    socket it must be the same error with the same words."""

    def refuse(_source, _name):
        raise ValueError("Thoth can attach images and videos only")

    service, _calls = fake_service()
    service.attachments = SimpleNamespace(keep=refuse)
    with (
        box_client(tmp_path, service) as (client, call),
        pytest.raises(ValueError, match=r"^Thoth can attach images and videos only$"),
    ):
        call(client.attachments.keep, HOME / "notes.txt", "notes.txt")
