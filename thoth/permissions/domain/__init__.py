"""The permissions module's data: what is decided about a request."""

from thoth.permissions.domain.allowed import Allowed
from thoth.permissions.domain.answer import Answer
from thoth.permissions.domain.asking import Asking
from thoth.permissions.domain.refused import Refused

#: What the Harness decided about a ``ToolRequested``, passed on in its place.
Decision = Allowed | Refused | Asking

__all__ = ["Allowed", "Answer", "Asking", "Decision", "Refused"]
