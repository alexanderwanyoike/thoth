import time
from typing import cast

from thoth.accounts import ModelInfo, Provider, SignIn, SignInState
from thoth.engine import ModelRef
from thoth.settings import Models
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea
from thoth.way_in.socket_media import SocketMedia

_SETTINGS_TTL = 2.0


class SocketAccounts(SocketArea):
    def __init__(self, rpc: RpcClient) -> None:
        super().__init__(rpc)
        self.media = SocketMedia(rpc)
        self._settings_cache: tuple[Models, float] | None = None

    def clear_cache(self) -> None:
        self._settings_cache = None

    def providers(self) -> list[Provider]:
        return cast(list[Provider], self._call("accounts.providers"))

    def connect_key(self, provider: str, key: str) -> None:
        self._call("accounts.connect_key", provider, key)
        self.clear_cache()

    def start_sign_in(self, provider: str, method: str) -> SignIn:
        return cast(SignIn, self._call("accounts.start_sign_in", provider, method))

    def sign_in_state(self, provider: str, attempt: str) -> SignInState:
        state = cast(
            SignInState, self._call("accounts.sign_in_state", provider, attempt)
        )
        if state.status == "complete":
            self.clear_cache()
        return state

    def finish_sign_in(self, provider: str, attempt: str, code: str | None) -> None:
        self._call("accounts.finish_sign_in", provider, attempt, code)
        self.clear_cache()

    def connector_sign_in(self, integration: str) -> SignIn:
        return cast(SignIn, self._call("accounts.connector_sign_in", integration))

    def models(self) -> list[ModelInfo]:
        return cast(list[ModelInfo], self._call("accounts.models"))

    def settings(self) -> Models:
        cached = self._settings_cache
        if cached is not None and time.monotonic() - cached[1] < _SETTINGS_TTL:
            return cached[0]
        result, answered = self._answered_or("accounts.settings", Models(None, None))
        if answered:
            self._settings_cache = (result, time.monotonic())
        return result

    def choose_model(self, session: str | None, model: ModelRef) -> Models:
        result = cast(Models, self._call("accounts.choose_model", session, model))
        self._settings_cache = (result, time.monotonic())
        return result
