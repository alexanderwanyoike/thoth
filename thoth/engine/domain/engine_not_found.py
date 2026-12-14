from thoth.engine.domain.engine_error import EngineError


class EngineNotFound(EngineError):
    """The Engine has no such Conversation, request or form: it is gone."""
