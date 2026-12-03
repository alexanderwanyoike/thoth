"""The conversations module's data."""

from thoth.engine import Event
from thoth.harness import Decision

#: What a Conversation is told of. It is an Engine event, or the Harness's
#: decision on one.
Change = Event | Decision
