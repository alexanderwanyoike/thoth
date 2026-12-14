from thoth.engine import AttachmentRefused
from thoth.way_in.route import Route
from thoth.way_in.rpc_message import RpcFailure
from thoth.way_in.wire_value import arguments


def test_route_rejects_invalid_arguments_without_invoking_the_service() -> None:
    called = []
    route = Route(lambda value: called.append(value), (str,))
    assert route.invoke(arguments(42)) == RpcFailure(-32602, "Invalid params")
    assert route.invoke({"type": "invalid"}) == RpcFailure(-32602, "Invalid params")
    assert called == []


def test_an_expected_service_failure_is_not_an_invalid_parameter_error() -> None:
    def refused(_value):
        raise ValueError("Operation refused")

    route = Route(refused, (str,))
    assert route.invoke(arguments("valid")) == RpcFailure(-32000, "Operation refused")


def test_an_engine_error_is_told_to_the_window_with_its_own_text() -> None:
    from thoth.engine import EngineBusy

    def busy(_value: str) -> None:
        raise EngineBusy("HTTP 409: Session is busy")

    route = Route(busy, (str,))
    assert route.invoke(arguments("ses_1")) == RpcFailure(
        -32000, "HTTP 409: Session is busy"
    )


def test_a_refused_attachment_reaches_the_screen_with_its_reason() -> None:
    """Queued or sent now, a question the Engine refuses fails on the route;
    the person must read why, not an internal error."""

    def queued(_text):
        raise AttachmentRefused("GPT-5 cannot see pictures.")

    route = Route(queued, (str,))
    assert route.invoke(arguments("and this?")) == RpcFailure(
        -32000, "GPT-5 cannot see pictures."
    )
