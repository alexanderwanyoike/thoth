from thoth.engine.domain.engine_error import EngineError


class EngineBusy(EngineError):
    """The Conversation is still answering, so the Engine refused the call."""
