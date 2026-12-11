from collections.abc import Callable

from thoth.background import Background
from thoth.conversations import Conversation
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

    def for_conversation(self, conversation: Conversation, model: ModelRef) -> None:
        """A draft keeps the model until its first question carries it; a
        Conversation under way switches to it."""
        if conversation.session is None:
            conversation.model = model
            return
        self.choose(conversation.session, model)

    def choose(self, session: str | None, model: ModelRef) -> None:
        self._actions.submit(lambda: self._client.choose_model(session, model))
