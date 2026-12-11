"""The Accounts router: the Providers of every Engine, as one list."""

import pytest

from thoth.accounts import Provider, SignIn
from thoth.accounts.application.accounts_router import AccountsRouter
from thoth.engine import EngineError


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
