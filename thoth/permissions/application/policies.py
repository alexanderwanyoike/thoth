from thoth.permissions.application.ask_the_person import AskThePerson
from thoth.permissions.application.auto_mode import AutoMode
from thoth.permissions.ports import AutoModeSetting, RequestPolicy


class Policies:
    """Which policy answers requests now, by the person's Auto mode setting."""

    def __init__(
        self, setting: AutoModeSetting, auto: AutoMode, ask: AskThePerson
    ) -> None:
        self._setting = setting
        self._auto = auto
        self._ask = ask

    def current(self) -> RequestPolicy:
        return self._auto if self._setting.auto_mode() else self._ask
