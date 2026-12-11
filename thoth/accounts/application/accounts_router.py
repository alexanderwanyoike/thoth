"""The Accounts router: every Engine's Providers, as one Accounts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from thoth.engine import OPENCODE, EngineError

if TYPE_CHECKING:
    from thoth.accounts import Accounts, ModelInfo, Provider, SignIn, SignInState


class AccountsRouter:
    """The Accounts of every connected Engine as one, so Providers need not
    know where each row comes from."""

    def __init__(self, default: str = OPENCODE) -> None:
        self._accounts: dict[str, Accounts] = {}
        #: Which Engine owns each Provider it has listed.
        self._owners: dict[str, str] = {}
        self._default = default

    def use(self, name: str, accounts: Accounts) -> None:
        """The Engine ``name`` connected, or connected again."""
        self._accounts[name] = accounts

    def _of(self, provider: str) -> Accounts:
        return self._accounts[self._owners.get(provider, self._default)]

    def providers(self) -> list[Provider]:
        """Every Engine's Providers; one that fails is left out, unless all
        do, when its failure is the answer."""
        found: list[Provider] = []
        failures: list[EngineError] = []
        for name, accounts in list(self._accounts.items()):
            try:
                listed = accounts.providers()
            except EngineError as failure:
                failures.append(failure)
                continue
            self._owners.update(dict.fromkeys((p.id for p in listed), name))
            found.extend(listed)
        if failures and len(failures) == len(self._accounts):
            raise failures[0]
        return found

    def connect_key(self, provider: str, key: str) -> None:
        self._of(provider).connect_key(provider, key)

    def start_sign_in(self, provider: str, method: str) -> SignIn:
        return self._of(provider).start_sign_in(provider, method)

    def sign_in_state(self, provider: str, attempt: str) -> SignInState:
        return self._of(provider).sign_in_state(provider, attempt)

    def finish_sign_in(self, provider: str, attempt: str, code: str | None) -> None:
        self._of(provider).finish_sign_in(provider, attempt, code)

    def connector_sign_in(self, integration: str) -> SignIn:
        """MCP servers sign in through opencode's integrations."""
        return self._accounts[self._default].connector_sign_in(integration)

    def models(self) -> list[ModelInfo]:
        """Every Engine's models, by the same rule as the Providers."""
        found: list[ModelInfo] = []
        failures: list[EngineError] = []
        for accounts in list(self._accounts.values()):
            try:
                found.extend(accounts.models())
            except EngineError as failure:
                failures.append(failure)
        if failures and len(failures) == len(self._accounts):
            raise failures[0]
        return found
