"""The Accounts router: the Providers of every Engine, as one list."""

import pytest

from thoth.accounts import ModelInfo, Provider, SignIn, SignInState
from thoth.accounts.application.accounts_router import AccountsRouter
from thoth.engine import EngineError, ModelRef


def provider(name: str) -> Provider:
    return Provider(name, name.title(), (), connected=False)


class FakeAccounts:
    def __init__(self, *providers: Provider, fails: bool = False) -> None:
        self._providers = list(providers)
        self._fails = fails
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def providers(self) -> list[Provider]:
        if self._fails:
            raise EngineError("HTTP 500: down")
        return self._providers

    def connect_key(self, provider: str, key: str) -> None:
        self.calls.append(("connect_key", (provider, key)))

    def start_sign_in(self, provider: str, method: str) -> SignIn:
        self.calls.append(("start_sign_in", (provider, method)))
        return SignIn(provider, "att_1", "https://example.test", "", False)

    def sign_in_state(self, provider: str, attempt: str) -> SignInState:
        self.calls.append(("sign_in_state", (provider, attempt)))
        return SignInState("complete", "")

    def finish_sign_in(self, provider: str, attempt: str, code: str | None) -> None:
        self.calls.append(("finish_sign_in", (provider, attempt, code)))

    def connector_sign_in(self, integration: str) -> SignIn:
        self.calls.append(("connector_sign_in", (integration,)))
        return SignIn(integration, "att_2", "https://example.test", "", False)

    def models(self) -> list[ModelInfo]:
        return []


def router(opencode: FakeAccounts, claude: FakeAccounts) -> AccountsRouter:
    routed = AccountsRouter()
    routed.use("opencode", opencode)
    routed.use("claude", claude)
    return routed


def test_the_providers_of_every_engine_show() -> None:
    routed = router(
        FakeAccounts(provider("openai")), FakeAccounts(provider("claude-code"))
    )
    assert [p.id for p in routed.providers()] == ["openai", "claude-code"]


def test_an_engine_that_fails_does_not_hide_the_others() -> None:
    routed = router(FakeAccounts(provider("openai")), FakeAccounts(fails=True))
    assert [p.id for p in routed.providers()] == ["openai"]


def test_with_every_engine_failing_the_failure_shows() -> None:
    routed = router(FakeAccounts(fails=True), FakeAccounts(fails=True))
    with pytest.raises(EngineError, match="down"):
        routed.providers()


def test_each_account_call_reaches_the_engine_that_owns_the_provider() -> None:
    opencode = FakeAccounts(provider("openai"))
    claude = FakeAccounts(provider("claude-code"))
    routed = router(opencode, claude)
    routed.providers()
    routed.connect_key("openai", "sk-test")
    routed.start_sign_in("claude-code", "claude-ai")
    assert opencode.calls == [("connect_key", ("openai", "sk-test"))]
    assert claude.calls == [("start_sign_in", ("claude-code", "claude-ai"))]


def test_the_models_of_every_engine_show_and_one_that_fails_hides_none() -> None:
    gpt = ModelInfo(ModelRef("openai", "gpt-6.1"), "GPT 6.1")
    opus = ModelInfo(ModelRef("anthropic", "claude-opus-5-5", "claude"), "Opus 5.5")
    opencode, claude, gemini = FakeAccounts(), FakeAccounts(), FakeAccounts()
    opencode.models = lambda: [gpt]
    claude.models = lambda: [opus]

    def down() -> list[ModelInfo]:
        raise EngineError("not signed in")

    gemini.models = down
    routed = router(opencode, claude)
    routed.use("gemini", gemini)
    assert routed.models() == [gpt, opus]


def test_signing_in_goes_on_with_the_engine_that_started_it() -> None:
    opencode, claude = FakeAccounts(provider("openai")), FakeAccounts()
    claude.providers = lambda: [provider("claude-code")]
    routed = router(opencode, claude)
    routed.providers()
    routed.sign_in_state("claude-code", "att_1")
    routed.finish_sign_in("claude-code", "att_1", None)
    assert claude.calls == [
        ("sign_in_state", ("claude-code", "att_1")),
        ("finish_sign_in", ("claude-code", "att_1", None)),
    ]


def test_an_mcp_server_signs_in_through_opencode() -> None:
    opencode = FakeAccounts()
    router(opencode, FakeAccounts()).connector_sign_in("github")
    assert opencode.calls == [("connector_sign_in", ("github",))]


def test_a_provider_two_engines_list_stays_with_the_first() -> None:
    """The row shown and the Engine its calls reach must be the same."""
    opencode = FakeAccounts(provider("anthropic"))
    claude = FakeAccounts(provider("anthropic"), provider("claude-code"))
    routed = router(opencode, claude)
    assert [p.id for p in routed.providers()] == ["anthropic", "claude-code"]
    routed.connect_key("anthropic", "sk-test")
    assert (opencode.calls, claude.calls) == (
        [("connect_key", ("anthropic", "sk-test"))],
        [],
    )


def test_an_engine_not_connected_says_so() -> None:
    with pytest.raises(EngineError, match="opencode Engine is not connected"):
        AccountsRouter().connect_key("openai", "sk-test")
