import pytest

from thoth.way_in.rpc_message import VERSION, Request, RpcFailure, line_of, request_from
from thoth.way_in.rpc_session import RpcSession


@pytest.mark.parametrize(
    ("payload", "code"),
    (
        (b"no", -32700),
        (b'{"jsonrpc":"2.0","id":true,"method":"Hello"}', -32600),
        (b'{"jsonrpc":"1.0","id":1,"method":"Hello"}', -32600),
        (b'{"jsonrpc":"2.0","id":1,"method":8}', -32600),
        (b'{"jsonrpc":"2.0","id":1,"method":"Hello","params":NaN}', -32700),
    ),
)
def test_invalid_messages_return_an_rpc_error(payload, code):
    result = request_from(payload)
    assert isinstance(result, RpcFailure)
    assert result.code == code


def test_invalid_params_keeps_the_request_id() -> None:
    session = RpcSession(lambda *_: None)
    response = session.receive(
        b'{"jsonrpc":"2.0","id":42,"method":"Hello","params":[1]}'
    )
    assert response["id"] == 42
    assert response["error"] == {"code": -32602, "message": "Invalid params"}


def test_string_request_ids_and_missing_params_are_valid() -> None:
    assert request_from(b'{"jsonrpc":"2.0","id":"abc","method":"Hello"}') == Request(
        "abc", "Hello", {}
    )


@pytest.mark.parametrize(
    ("failure", "code"), ((KeyError("key"), -32603), (OSError("private"), -32603))
)
def test_dispatch_failure_produces_an_error_without_echoing_details(failure, code):
    def dispatch(*_args):
        raise failure

    session = RpcSession(dispatch)
    session.receive(
        line_of(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "Hello",
                "params": {"version": VERSION},
            }
        )
    )
    response = session.receive(b'{"jsonrpc":"2.0","id":2,"method":"read"}')
    assert response["id"] == 2
    assert response["error"]["code"] == code
    assert "private" not in str(response)


def test_recursion_failure_is_a_parse_error(monkeypatch) -> None:
    def too_deep(*_args, **_kwargs):
        raise RecursionError

    monkeypatch.setattr("thoth.way_in.rpc_message.json.loads", too_deep)
    assert request_from(b"[]") == RpcFailure(-32700, "Parse error")


def test_old_engine_state_schema_is_refused_during_hello():
    session = RpcSession(lambda *_: None)
    response = session.receive(
        line_of(
            {"jsonrpc": "2.0", "method": "Hello", "id": 1, "params": {"version": 1}}
        )
    )
    assert response["error"]["code"] == -32001
    assert not session.ready


def test_an_internal_error_is_written_where_the_box_keeps_it(capsys) -> None:
    """The Screen gets only "Internal error"; under systemd, stderr goes to
    the journal, so the box keeps why."""

    def dispatch(*_args):
        raise KeyError("the private reason")

    session = RpcSession(dispatch)
    session.receive(
        line_of(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "Hello",
                "params": {"version": VERSION},
            }
        )
    )
    session.receive(b'{"jsonrpc":"2.0","id":2,"method":"history.list"}')
    logged = capsys.readouterr().err
    assert "history.list" in logged
    assert "KeyError" in logged
    assert "the private reason" in logged


def test_a_newer_screen_refused_by_the_service_is_noticed() -> None:
    """A Screen upgraded first is refused by the old service; the old service
    must then not wait for a card only that Screen could answer."""
    from thoth.way_in.socket_policy import SocketPolicy

    newer: list[bool] = []
    session = RpcSession(
        lambda *_: None, policy=SocketPolicy(on_newer_screen=lambda: newer.append(True))
    )
    for version in (VERSION - 1, VERSION + 1):
        session.receive(
            line_of(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "Hello",
                    "params": {"version": version},
                }
            )
        )
    assert newer == [True]


def ready_session(on_box: bool, dispatched: list[str]) -> RpcSession:
    from thoth.way_in.socket_policy import SocketPolicy

    session = RpcSession(
        lambda method, _params: dispatched.append(method),
        policy=SocketPolicy(on_box=on_box),
    )
    hello = {"version": VERSION, "on_box": on_box}
    session.receive(
        line_of({"jsonrpc": "2.0", "id": 1, "method": "Hello", "params": hello})
    )
    return session


@pytest.mark.parametrize("method", ("embeds.fetched", "embeds.allowed", "embeds.allow"))
def test_only_the_box_may_have_the_service_fetch_an_answers_picture(
    method: str,
) -> None:
    """The service answers with a path on the box, which a peer on the remote
    socket cannot open; and it must not fetch addresses for one, or allow
    sites in the person's name."""
    fetch = {"jsonrpc": "2.0", "id": 2, "method": method, "params": {}}
    dispatched: list[str] = []

    remote = ready_session(False, dispatched).receive(line_of(fetch))
    ready_session(True, dispatched).receive(line_of(fetch))

    assert remote["error"]["message"] == "Show pictures on the box"
    assert dispatched == [method]
