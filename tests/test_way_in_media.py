from types import SimpleNamespace

import pytest

from thoth.way_in.in_process_media import InProcessMedia


@pytest.mark.parametrize(
    ("method", "target", "args", "expected"),
    [
        ("connected", "media", (), True),
        ("save_key", "media", ("test-key",), None),
        ("remove_key", "media", (), None),
        ("limit", "media", (), 30),
        ("set_limit", "media", (30,), None),
    ],
)
def test_media_client_routes_each_call(method, target, args, expected) -> None:
    calls = []

    def action(*given):
        calls.append(given)
        return expected

    client = InProcessMedia(SimpleNamespace(**{method: action}))
    assert getattr(client, method)(*args) == expected
    assert calls == [args]
