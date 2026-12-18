"""The order, visibility and actions of cards on the Providers page."""

from dataclasses import dataclass

from thoth.accounts import FEATURED, Provider, SignInPage


@dataclass(frozen=True)
class ProviderCard:
    provider: Provider

    @property
    def pinned(self) -> bool:
        """Shown whatever the search; the rest show only when searched for."""
        return self.provider.id in FEATURED or self.provider.has_account

    def visible(self, query: str) -> bool:
        if self.pinned:
            return True
        return bool(query) and query in self.provider.name.lower()

    @property
    def sign_in_again(self) -> str | None:
        pages = self.provider.sign_in_pages()
        return pages[0].method if self.provider.has_account and pages else None

    @property
    def sign_in(self) -> list[SignInPage]:
        return [] if self.provider.has_account else self.provider.sign_in_pages()

    @property
    def add_key(self) -> bool:
        return not self.provider.connected and any(
            method.kind == "key" for method in self.provider.methods
        )


def provider_cards(providers: list[Provider]) -> list[ProviderCard]:
    rank = {name: index for index, name in enumerate(FEATURED)}
    ordered = sorted(
        providers, key=lambda p: (rank.get(p.id, len(FEATURED)), not p.has_account)
    )
    return [ProviderCard(provider) for provider in ordered]


#: Enough to find a Provider by name, few enough to read at a glance.
MOST_RESULTS = 5


def search_results(cards: list[ProviderCard], query: str) -> list[ProviderCard]:
    """The cards a search reveals: those not pinned whose name holds the query."""
    found = [card for card in cards if not card.pinned and card.visible(query)]
    found.sort(key=lambda card: not card.provider.name.lower().startswith(query))
    return found[:MOST_RESULTS]
