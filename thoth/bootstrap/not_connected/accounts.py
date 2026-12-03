from thoth.accounts import ModelInfo, Provider, SignIn, SignInState
from thoth.bootstrap.not_connected.error import EngineNotConnected


class NotConnectedAccounts:
    """No Providers and no models until the Engine connects."""

    def providers(self) -> list[Provider]:
        return []

    def models(self) -> list[ModelInfo]:
        return []

    def connect_key(self, provider: str, key: str) -> None:
        raise EngineNotConnected

    def start_sign_in(self, provider: str, method: str) -> SignIn:
        raise EngineNotConnected

    def sign_in_state(self, provider: str, attempt: str) -> SignInState:
        raise EngineNotConnected

    def finish_sign_in(self, provider: str, attempt: str, code: str | None) -> None:
        raise EngineNotConnected

    def connector_sign_in(self, integration: str) -> SignIn:
        raise EngineNotConnected
