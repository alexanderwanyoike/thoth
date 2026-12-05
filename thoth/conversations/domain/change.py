"""What a Conversation is told of."""

from thoth.engine import Event
from thoth.permissions import Decision

#: What a Conversation is told of. It is an Engine event, or the Harness's
#: decision on one.
Change = Event | Decision
