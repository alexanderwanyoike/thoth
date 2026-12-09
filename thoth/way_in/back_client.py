from typing import Protocol

from thoth.programs import WentBack


class BackClient(Protocol):
    def go_back(self, session: str, message: str, questions: int) -> WentBack: ...
