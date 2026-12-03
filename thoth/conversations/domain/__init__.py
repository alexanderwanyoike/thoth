"""The conversations module's data."""

from thoth.conversations.domain.change import Change
from thoth.conversations.domain.history_read import HistoryRead
from thoth.conversations.domain.not_sent import NotSent
from thoth.conversations.domain.queued import Queued
from thoth.conversations.domain.sent import Sent
from thoth.conversations.domain.unread import becomes_unread

#: What asking reports, for the window to show.
AskingChange = Sent | NotSent | Queued

__all__ = [
    "AskingChange",
    "Change",
    "HistoryRead",
    "NotSent",
    "Queued",
    "Sent",
    "becomes_unread",
]
