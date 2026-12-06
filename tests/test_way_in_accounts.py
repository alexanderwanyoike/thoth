from types import SimpleNamespace

import pytest

from thoth.accounts import ModelInfo, Provider, SignIn, SignInState
from thoth.engine import ModelRef
from thoth.settings import Models
from thoth.way_in.in_process_accounts import InProcessAccounts


@pytest.mark.parametrize(
    ("method", "target", "args", "expected"),
    [
        ("providers", "accounts", (), [Provider("p", "Provider", (), True)]),
        ("connect_key", "accounts", ("p", "test-key"), None),
        (
            "start_sign_in",
            "accounts",
            ("p", "method"),
            SignIn("p", "attempt", "https://example.test", "", False),
        ),
        ("sign_in_state", "accounts", ("p", "attempt"), SignInState("pending", "")),
        ("finish_sign_in", "accounts", ("p", "attempt", "code"), None),
        (
            "connector_sign_in",
            "accounts",
            ("integration",),
            SignIn("p", "attempt", "https://example.test", "", False),
        ),
        ("models", "accounts", (), [ModelInfo(ModelRef("p", "m"), "Model")]),
        ("settings", "model", (), Models(None, None)),
        (
            "keep_model",
            "model",
            (ModelRef("p", "m"),),
            Models(ModelRef("p", "m"), None),
        ),
        ("use_model", "model", ("ses_1", ModelRef("p", "m")), None),
    ],
)
def test_account_client_routes_each_call(method, target, args, expected) -> None:
    calls = []

    def action(*given):
        calls.append(given)
        return expected

    accounts = (
        SimpleNamespace(**{method: action})
        if target == "accounts"
        else SimpleNamespace()
    )
    model = (
        SimpleNamespace(**{method: action}) if target == "model" else SimpleNamespace()
    )
    client = InProcessAccounts(lambda: accounts, model, SimpleNamespace())
    assert getattr(client, method)(*args) == expected
    assert calls == [args]


def test_provider_reads_follow_the_current_engine_connection() -> None:
    one = Provider("one", "One", (), True)
    two = Provider("two", "Two", (), True)
    current = [SimpleNamespace(providers=lambda: [one])]
    client = InProcessAccounts(lambda: current[0], SimpleNamespace(), SimpleNamespace())
    assert client.providers() == [one]
    current[0] = SimpleNamespace(providers=lambda: [two])
    assert client.providers() == [two]
