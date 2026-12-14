from osiris.platform import HttpError

from thoth.engine import EngineBusy, EngineError, EngineNotFound

_BY_STATUS: dict[int, type[EngineError]] = {404: EngineNotFound, 409: EngineBusy}


def engine_error(error: HttpError) -> EngineError:
    """opencode's HTTP error in the Engine's words, keeping its text."""
    return _BY_STATUS.get(error.status, EngineError)(str(error))
