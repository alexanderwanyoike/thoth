from dataclasses import dataclass


@dataclass(frozen=True)
class EngineState:
    connected: bool
    problem: str
    pid: int | None
    starting: bool = False
    service_reached: bool = True
