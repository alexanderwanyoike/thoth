from thoth.accounts import Method, Provider
from thoth.ui.providers_presenter import provider_cards, search_results

KEY = Method(id=None, kind="key", label="API key")


def _names(query: str, providers: list[Provider]) -> list[str]:
    return [
        card.provider.name for card in search_results(provider_cards(providers), query)
    ]


def test_a_search_finds_at_most_five_providers() -> None:
    providers = [Provider(f"p{n}", f"Provider {n}", (KEY,), False) for n in range(9)]
    assert len(_names("provider", providers)) == 5
