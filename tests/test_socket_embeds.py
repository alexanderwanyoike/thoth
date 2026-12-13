from pathlib import Path
from typing import cast

import pytest

from thoth.way_in.remote_error import RemoteError
from thoth.way_in.rpc_client import CALL_TIMEOUT, RpcClient
from thoth.way_in.socket_embeds import SocketEmbeds
from thoth.way_in.wire_value import encode_value

SHOT = "https://example.test/shot.png"


class Rpc:
    def __init__(self, fails: Exception | None = None) -> None:
        self.fails = fails
        self.timeouts: list[float] = []

    def call(self, method: str, params: object, *, timeout: float) -> object:
        self.timeouts.append(timeout)
        if self.fails is not None:
            raise self.fails
        return encode_value(Path("/home/tester/.cache/osiris/harness/embeds/1"))


def test_a_download_is_given_longer_than_other_calls() -> None:
    """A large video takes longer than the service takes to answer."""
    rpc = Rpc()
    SocketEmbeds(cast(RpcClient, rpc)).fetched(SHOT)
    assert rpc.timeouts[0] > CALL_TIMEOUT


def test_a_download_that_took_too_long_says_so() -> None:
    """A timed-out call has no message, which left the reason empty."""
    with pytest.raises(ValueError, match=r"^The download took too long$"):
        SocketEmbeds(cast(RpcClient, Rpc(TimeoutError()))).fetched(SHOT)


@pytest.mark.parametrize("call", ("allowed", "allow"))
def test_a_site_question_the_service_refused_says_why(call: str) -> None:
    """A remote Screen is refused; the reason must reach the card, not stop
    the window's background work."""
    refused = Rpc(RemoteError(-32600, "Show pictures on the box"))
    with pytest.raises(ValueError, match=r"^Show pictures on the box$"):
        getattr(SocketEmbeds(cast(RpcClient, refused)), call)("example.test")


@pytest.mark.parametrize("call", ("allowed", "allow"))
def test_a_site_question_with_no_answer_says_so(call: str) -> None:
    """A timed-out call has no message, which left the reason empty."""
    late = Rpc(TimeoutError())
    with pytest.raises(ValueError, match=r"^The service did not answer in time$"):
        getattr(SocketEmbeds(cast(RpcClient, late)), call)("example.test")
