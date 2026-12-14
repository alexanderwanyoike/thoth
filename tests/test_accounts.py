"""Connecting the person's own accounts through the opencode service."""

from __future__ import annotations

import pytest
from osiris.platform import FakeHttpClient, HttpError

from thoth.accounts import (
    Method,
    ModelInfo,
    Provider,
    SignIn,
    SignInPage,
    SignInState,
)
from thoth.accounts.adapters.opencode import OpencodeAccounts
from thoth.engine import EngineError, ModelRef
from thoth.engine.adapters.opencode import Service, ServiceClient

URL = "http://127.0.0.1:49374"

# As opencode 2.0.32 lists it, with no account connected.
OPENAI = {
    "id": "openai",
    "name": "OpenAI",
    "methods": [
        {"type": "key"},
        {"type": "env", "names": ["OPENAI_API_KEY"]},
        {
            "id": "chatgpt-token-sharing",
            "type": "oauth",
            "label": "Sign in with ChatGPT",
        },
        {
            "id": "chatgpt-headless",
            "type": "oauth",
            "label": "Codex device code (legacy)",
        },
    ],
    "connections": [],
}


def accounts(http: FakeHttpClient) -> OpencodeAccounts:
    return OpencodeAccounts(ServiceClient(http, Service(URL, "secret")))


def test_a_provider_lists_the_ways_a_person_can_sign_in() -> None:
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/integration"): {"data": [OPENAI]}}
    )
    assert accounts(http).providers() == [
        Provider(
            id="openai",
            name="OpenAI",
            methods=(
                Method(id=None, kind="key", label="API key"),
                Method(
                    id="chatgpt-token-sharing",
                    kind="oauth",
                    label="Sign in with ChatGPT",
                ),
            ),
            connected=False,
        )
    ]


def test_a_provider_with_a_working_credential_is_connected() -> None:
    signed_in = {
        **OPENAI,
        "connections": [
            {
                "type": "credential",
                "id": "cred_1",
                "label": "ChatGPT",
                "method": "oauth",
            }
        ],
    }
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/integration"): {"data": [signed_in]}}
    )
    assert accounts(http).providers()[0].connected


def test_a_connection_that_needs_signing_in_again_is_not_connected() -> None:
    expired = {
        **OPENAI,
        "connections": [
            {
                "type": "credential",
                "id": "cred_1",
                "label": "ChatGPT",
                "method": "oauth",
                "status": {"status": "needs_auth", "message": "Sign in again"},
            }
        ],
    }
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/integration"): {"data": [expired]}}
    )
    assert not accounts(http).providers()[0].connected


@pytest.mark.parametrize(
    ("statuses", "needs_sign_in"),
    [
        ([], None),
        ([None], None),
        ([{"status": "needs_auth", "message": "Expired"}], "Expired"),
        # One working account is enough.
        ([{"status": "needs_auth", "message": "Expired"}, None], None),
    ],
)
def test_a_provider_says_why_its_account_needs_signing_in_again(
    statuses: list[dict[str, str] | None], needs_sign_in: str | None
) -> None:
    connections = [
        {"type": "credential"} | ({"status": status} if status else {})
        for status in statuses
    ]
    listed = {**OPENAI, "connections": connections}
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/integration"): {"data": [listed]}}
    )
    assert accounts(http).providers()[0].needs_sign_in == needs_sign_in


def test_an_api_key_is_given_to_the_engine_for_that_provider() -> None:
    path = f"{URL}/api/integration/opencode-go/connect/key"
    http = FakeHttpClient(replies={("POST", path): None})
    accounts(http).connect_key("opencode-go", "sk-test")
    assert http.requests == [("POST", path, {"key": "sk-test"})]


def test_signing_in_starts_an_attempt_with_a_page_to_open() -> None:
    path = f"{URL}/api/integration/openai/connect/oauth"
    attempt = {
        "attemptID": "att_1",
        "url": "https://auth.openai.com/authorize?x=1",
        "instructions": "Sign in, then return here.",
        "mode": "auto",
        "time": {"created": 1, "expires": 2},
    }
    http = FakeHttpClient(replies={("POST", path): {"data": attempt}})
    sign_in = accounts(http).start_sign_in("openai", "chatgpt-token-sharing")
    assert http.requests == [("POST", path, {"methodID": "chatgpt-token-sharing"})]
    assert sign_in == SignIn(
        provider="openai",
        attempt="att_1",
        url="https://auth.openai.com/authorize?x=1",
        instructions="Sign in, then return here.",
        needs_code=False,
    )


def test_a_sign_in_in_code_mode_asks_the_person_to_paste_a_code_back() -> None:
    path = f"{URL}/api/integration/openai/connect/oauth"
    attempt = {
        "attemptID": "att_2",
        "url": "https://auth.openai.com/device",
        "instructions": "Enter the code shown.",
        "mode": "code",
        "time": {"created": 1, "expires": 2},
    }
    http = FakeHttpClient(replies={("POST", path): {"data": attempt}})
    assert accounts(http).start_sign_in("openai", "chatgpt-headless").needs_code


@pytest.mark.parametrize(
    ("reply", "state"),
    [
        ({"status": "pending"}, SignInState("pending", "")),
        ({"status": "complete"}, SignInState("complete", "")),
        ({"status": "failed", "message": "Denied"}, SignInState("failed", "Denied")),
        ({"status": "expired"}, SignInState("expired", "")),
    ],
)
def test_a_sign_in_reports_how_far_it_has_got(
    reply: dict[str, str], state: SignInState
) -> None:
    path = f"{URL}/api/integration/openai/connect/oauth/att_1"
    times = {"time": {"created": 1, "expires": 2}}
    http = FakeHttpClient(replies={("GET", path): {"data": {**reply, **times}}})
    assert accounts(http).sign_in_state("openai", "att_1") == state


def test_finishing_a_sign_in_passes_the_code_the_person_pasted() -> None:
    path = f"{URL}/api/integration/openai/connect/oauth/att_2/complete"
    http = FakeHttpClient(replies={("POST", path): None})
    accounts(http).finish_sign_in("openai", "att_2", "ABCD-1234")
    assert http.requests == [("POST", path, {"code": "ABCD-1234"})]


def test_finishing_a_sign_in_that_needs_no_code_sends_none() -> None:
    path = f"{URL}/api/integration/openai/connect/oauth/att_1/complete"
    http = FakeHttpClient(replies={("POST", path): None})
    accounts(http).finish_sign_in("openai", "att_1", None)
    assert http.requests == [("POST", path, {"code": None})]


def test_the_models_the_engine_can_reach_are_listed_by_name() -> None:
    pickle = {
        "id": "big-pickle",
        "modelID": "big-pickle",
        "providerID": "opencode",
        "name": "Big Pickle",
        "enabled": True,
    }
    http = FakeHttpClient(replies={("GET", f"{URL}/api/model"): {"data": [pickle]}})
    assert accounts(http).models() == [
        ModelInfo(ModelRef("opencode", "big-pickle"), "Big Pickle")
    ]


def test_sign_in_methods_opencode_marks_as_legacy_are_not_offered() -> None:
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/integration"): {"data": [OPENAI]}}
    )
    labels = [m.label for m in accounts(http).providers()[0].methods]
    assert "Codex device code (legacy)" not in labels
    assert "Sign in with ChatGPT" in labels


def test_an_oauth_method_with_no_id_is_not_offered() -> None:
    nameless = {**OPENAI, "methods": [{"type": "oauth", "label": "Sign in"}]}
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/integration"): {"data": [nameless]}}
    )
    assert accounts(http).providers()[0].methods == ()


# As opencode 2.2.4 lists the sign-in an MCP server needs.
LINEAR = {
    "id": "mcp_27245be96d0b1111",
    "name": "linear",
    "metadata": {"source": "mcp"},
    "methods": [{"id": "mcp_27245be96d0b1111", "type": "oauth", "label": "linear"}],
    "connections": [],
}


def test_a_connectors_sign_in_is_not_offered_as_a_model_provider() -> None:
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/integration"): {"data": [OPENAI, LINEAR]}}
    )
    assert [p.id for p in accounts(http).providers()] == ["openai"]


def test_a_connector_signs_in_by_its_servers_own_sign_in_page() -> None:
    integration = LINEAR["id"]
    start = f"{URL}/api/integration/{integration}/connect/oauth"
    attempt = {
        "attemptID": "att_2",
        "url": "https://linear.app/oauth/authorize?x=1",
        "instructions": "",
        "mode": "auto",
        "time": {"created": 1, "expires": 2},
    }
    http = FakeHttpClient(
        replies={
            ("GET", f"{URL}/api/integration/{integration}"): {"data": LINEAR},
            ("POST", start): {"data": attempt},
        }
    )
    sign_in = accounts(http).connector_sign_in(integration)
    assert http.requests[-1] == ("POST", start, {"methodID": integration})
    assert sign_in.url == "https://linear.app/oauth/authorize?x=1"


def test_a_model_says_how_large_its_context_window_is() -> None:
    terra = {
        "id": "gpt-6.1-terra",
        "modelID": "gpt-6.1-terra",
        "providerID": "openai",
        "name": "GPT-6.1 Terra",
        "limit": {"context": 628000, "input": 500000, "output": 128000},
    }
    http = FakeHttpClient(replies={("GET", f"{URL}/api/model"): {"data": [terra]}})
    assert accounts(http).models()[0].context == 628000


def test_a_model_names_its_family_where_the_engine_knows_it() -> None:
    """The model menu shows the maker of the family (#222)."""
    terra = {
        "id": "gpt-6.1-terra",
        "providerID": "openai",
        "name": "GPT-6.1 Terra",
        "family": "gpt-6.1",
    }
    pickle = {"id": "big-pickle", "providerID": "opencode", "name": "Big Pickle"}
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/model"): {"data": [terra, pickle]}}
    )
    assert [m.family for m in accounts(http).models()] == ["gpt-6.1", ""]


def test_a_model_offers_its_effort_levels_as_the_engine_names_them() -> None:
    """opencode 2.x calls them variants; it lists no default among them, as
    leaving the variant out is the Provider's own default."""
    sol = {
        "id": "gpt-6.2-sol",
        "providerID": "openai",
        "name": "GPT-6.2 Sol",
        "variants": [
            {"id": "none"},
            {"id": "low", "body": {"reasoningEffort": "low"}},
            {"id": "medium"},
            {"id": "high"},
            {"id": "xhigh"},
        ],
    }
    pickle = {"id": "big-pickle", "providerID": "opencode", "name": "Big Pickle"}
    http = FakeHttpClient(
        replies={("GET", f"{URL}/api/model"): {"data": [sol, pickle]}}
    )
    assert [m.variants for m in accounts(http).models()] == [
        ("none", "low", "medium", "high", "xhigh"),
        (),
    ]


def test_a_provider_names_each_sign_in_page_it_can_start() -> None:
    provider = Provider(
        "openai",
        "OpenAI",
        (
            Method(id=None, kind="key", label="API key"),
            Method(id=None, kind="oauth", label="Sign in somewhere"),
            Method(
                id="chatgpt-token-sharing", kind="oauth", label="Sign in with ChatGPT"
            ),
        ),
        connected=True,
    )
    assert provider.sign_in_pages() == [
        SignInPage(label="Sign in with ChatGPT", method="chatgpt-token-sharing")
    ]


def test_an_http_error_from_opencode_comes_out_as_an_engine_error() -> None:
    """The routes tell the window an Engine error; opencode's HTTP is its own."""
    path = f"{URL}/api/integration/openai/connect/key"
    http = FakeHttpClient(replies={("POST", path): HttpError(400, "bad key")})
    with pytest.raises(EngineError, match="HTTP 400: bad key"):
        accounts(http).connect_key("openai", "sk-test")
