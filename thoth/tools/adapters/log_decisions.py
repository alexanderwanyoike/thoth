from thoth.log import HarnessLog


class LogDecisions:
    """The proposed skills the person kept or declined, in the Thoth log."""

    def __init__(self, log: HarnessLog) -> None:
        self._log = log

    def decided(self) -> dict[str, bool]:
        return self._log.decided()

    def record(self, name: str, *, kept: bool) -> None:
        self._log.write("skill-decided", name=name, kept=kept)
