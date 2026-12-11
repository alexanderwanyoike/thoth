"""The Accounts router: every Engine's Providers, as one Accounts."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, TypeVar

from thoth.engine import OPENCODE, EngineError

if TYPE_CHECKING:
    from thoth.accounts import Accounts, ModelInfo, Provider, SignIn, SignInState

T = TypeVar("T")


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

    def _named(self, name: str) -> Accounts:
        accounts = self._accounts.get(name)
        if accounts is None:
            raise EngineError(f"The {name} Engine is not connected")
        return accounts

    def _of(self, provider: str) -> Accounts:
        return self._named(self._owners.get(provider, self._default))

    def providers(self) -> list[Provider]:
        """Every Engine's Providers. An id two Engines list stays with the
        first, so the row shown is the one its calls reach."""
        owners: dict[str, str] = {}

        def listed(name: str, accounts: Accounts) -> list[Provider]:
            return [
                provider
                for provider in accounts.providers()
                if owners.setdefault(provider.id, name) == name
            ]

        found = self._each(listed)
        self._owners.update(owners)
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
        return self._named(self._default).connector_sign_in(integration)

    def models(self) -> list[ModelInfo]:
        """Every Engine's models, by the same rule as the Providers."""
        return self._each(lambda _name, accounts: accounts.models())

    def _each(self, read: Callable[[str, Accounts], list[T]]) -> list[T]:
        """What each Engine gives; one that fails is left out, unless all
        do, when its failure is the answer."""
        found: list[T] = []
        failures: list[EngineError] = []
        for name, accounts in list(self._accounts.items()):
            try:
                found.extend(read(name, accounts))
            except EngineError as failure:
                failures.append(failure)
        if failures and len(failures) == len(self._accounts):
            raise failures[0]
        return found
