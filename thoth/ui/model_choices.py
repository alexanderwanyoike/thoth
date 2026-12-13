from collections.abc import Callable

from thoth.background import Background
from thoth.engine import ModelRef
from thoth.ui.ordered_actions import OrderedActions
from thoth.way_in import AccountsClient


class ModelChoices:
    def __init__(
        self,
        client: AccountsClient,
        background: Background,
        refresh: Callable[[], object],
        failed: Callable[[Exception], None],
    ) -> None:
        self._client = client
        self._actions = OrderedActions(background, refresh, failed)

    def choose(
        self, session: str | None, model: ModelRef, switched: Callable[[], object]
    ) -> None:
        self._actions.submit(
            lambda: self._client.choose_model(session, model), switched
        )
