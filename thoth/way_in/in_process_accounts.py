from collections.abc import Callable

from thoth.accounts import (
    Accounts,
    ModelInfo,
    ModelSelection,
    Provider,
    SignIn,
    SignInState,
)
from thoth.engine import ModelRef
from thoth.settings import Models
from thoth.way_in.media_client import MediaClient


class InProcessAccounts:
    def __init__(
        self,
        current: Callable[[], Accounts],
        models: ModelSelection,
        media: MediaClient,
    ) -> None:
        self._current = current
        self._models = models
        self.media = media

    def providers(self) -> list[Provider]:
        return self._current().providers()

    def connect_key(self, provider: str, key: str) -> None:
        self._current().connect_key(provider, key)

    def start_sign_in(self, provider: str, method: str) -> SignIn:
        return self._current().start_sign_in(provider, method)

    def sign_in_state(self, provider: str, attempt: str) -> SignInState:
        return self._current().sign_in_state(provider, attempt)

    def finish_sign_in(self, provider: str, attempt: str, code: str | None) -> None:
        self._current().finish_sign_in(provider, attempt, code)

    def connector_sign_in(self, integration: str) -> SignIn:
        return self._current().connector_sign_in(integration)

    def models(self) -> list[ModelInfo]:
        return self._current().models()

    def settings(self) -> Models:
        return self._models.settings()

    def keep_model(self, model: ModelRef) -> Models:
        return self._models.keep_model(model)

    def use_model(self, session: str | None, model: ModelRef) -> None:
        self._models.use_model(session, model)
