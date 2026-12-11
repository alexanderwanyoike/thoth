import argparse
import json
from pathlib import Path

import pytest

from thoth.bootstrap import terminal
from thoth.permissions import Answer
from thoth.way_in.remote_error import RemoteError
from thoth.way_in.wire_value import decode_arguments


class StubClient:
    def __init__(self, path, notify):
        self.path = path
        self.notify = notify
        self.calls = []
        self.closed = False
        self.error = None
        self.waiting = False

    def start(self):
        pass

    def call(self, method, params):
        self.calls.append((method, decode_arguments(params)))
        if self.error is not None:
            raise self.error
        if method == "screen.show":
            self.notify("HistoryChanged", {"session": "ses"})
            self.notify("Snapshot", {"snapshot": {"sequence": 0}})
        return {"type": "test"}

    def wait_lost(self):
        self.waiting = True

    def close(self):
        self.closed = True


@pytest.fixture
def clients(monkeypatch):
    created = []

    def build(path, notify):
        client = StubClient(path, notify)
        created.append(client)
        return client

    monkeypatch.setattr(terminal, "RpcClient", build)
    return created


@pytest.mark.parametrize(
    ("argv", "method", "expected"),
    [
        (["list"], "history.load_history", []),
        (["read", "ses"], "history.conversation", ["ses"]),
        (["stop", "ses"], "conversation.stop", ["ses"]),
        (
            ["approve", "ses", "req", "deny", "--reply", "No"],
            "cards.answer_approval",
            ["ses", "req", Answer.DENY, "No"],
        ),
        (
            ["form", "ses", "req", '{"name":"Timer","choices":["a","b"]}'],
            "cards.answer_form",
            ["ses", "req", {"name": "Timer", "choices": ("a", "b")}],
        ),
    ],
)
def test_terminal_request_commands(clients, capsys, argv, method, expected):
    assert terminal.main(["--socket", "/tmp/box.sock", *argv]) == 0
    assert clients[0].path == Path("/tmp/box.sock")
    assert clients[0].calls == [(method, expected)]
    assert clients[0].closed
    assert json.loads(capsys.readouterr().out) == {"type": "test"}


def test_terminal_asks_with_a_unique_token(clients, capsys):
    assert (
        terminal.main(
            [
                "--socket",
                "/tmp/box.sock",
                "ask",
                "hello",
                "--session",
                "ses",
                "--folder",
                "/tmp/project",
            ]
        )
        == 0
    )
    method, values = clients[0].calls[0]
    assert method == "conversation.ask"
    assert values[:5] == ["ses", Path("/tmp/project"), None, "hello", ()]
    assert len(values[-1]) == 32
    assert json.loads(capsys.readouterr().out) == {"type": "test"}


def test_terminal_watches_the_remote_socket(clients, capsys, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/runtime")
    assert terminal.main(["--remote", "watch", "ses"]) == 1
    assert clients[0].path == Path("/runtime/osiris/harness/remote.sock")
    assert clients[0].calls == [("screen.show", ["ses", True])]
    assert clients[0].waiting and clients[0].closed
    captured = capsys.readouterr()
    assert captured.err.strip() == "Thoth is not reachable"
    assert json.loads(captured.out) == {
        "method": "Snapshot",
        "params": {"snapshot": {"sequence": 0}},
    }


@pytest.mark.parametrize("value", ["[]", '{"name":42}', '{"name":[42]}', "{"])
def test_terminal_rejects_invalid_form_answers(clients, capsys, value):
    assert (
        terminal.main(["--socket", "/tmp/box.sock", "form", "ses", "req", value]) == 2
    )
    assert not clients
    assert capsys.readouterr().err


def test_terminal_requires_a_socket_or_runtime_folder(clients, capsys, monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    assert terminal.main(["list"]) == 2
    assert not clients and "Set XDG_RUNTIME_DIR" in capsys.readouterr().err


@pytest.mark.parametrize(
    "error",
    [
        RemoteError(-32004, "answered on another screen"),
        OSError("not reachable"),
        KeyboardInterrupt(),
    ],
)
def test_terminal_closes_the_connection_on_failure_or_interrupt(
    monkeypatch, capsys, error
):
    client = StubClient(Path("/tmp/box.sock"), lambda *_: None)
    client.error = error
    monkeypatch.setattr(terminal, "RpcClient", lambda *_: client)
    assert terminal.main(["--socket", "/tmp/box.sock", "list"]) == (
        0 if isinstance(error, KeyboardInterrupt) else 1
    )
    assert client.closed
    if not isinstance(error, KeyboardInterrupt):
        assert str(error) in capsys.readouterr().err


def test_unknown_terminal_command_is_not_a_service_call():
    with pytest.raises(ValueError, match="Unknown command"):
        terminal.request_for(argparse.Namespace(command="unknown"))


def test_terminal_ask_reports_not_sent_as_failure(monkeypatch, capsys):
    def build(path, notify):
        client = StubClient(path, notify)

        def failed(_method, _params):
            notify(
                "Asking", {"event": "not_sent", "error": "Engine refused the question"}
            )

        client.call = failed
        return client

    monkeypatch.setattr(terminal, "RpcClient", build)
    assert terminal.main(["--socket", "/tmp/box.sock", "ask", "hello"]) == 1
    captured = capsys.readouterr()
    assert "Engine refused the question" in captured.err
    assert json.loads(captured.out.splitlines()[0])["params"]["event"] == "not_sent"


def test_interrupting_watch_is_a_normal_exit(clients, monkeypatch, capsys):
    def interrupt(_client):
        raise KeyboardInterrupt

    monkeypatch.setattr(StubClient, "wait_lost", interrupt)
    assert terminal.main(["--socket", "/tmp/box.sock", "watch", "ses"]) == 0
    assert clients[0].closed
    assert not capsys.readouterr().err
