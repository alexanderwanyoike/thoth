"""The conversations module owns Conversations, their questions and answers,
the steps of an answer, history, unread, notices and the context window.

Its public API is what this file exports. Its layers are described in
docs/ARCHITECTURE.md.
"""

from thoth.conversations.application import (
    Archive,
    Ask,
    AskingJobs,
    Delete,
    Hearing,
    HistoryJobs,
    LoadHistory,
    OpenPast,
    Queue,
    SendNow,
    Stop,
    TakeBack,
    Unread,
)
from thoth.conversations.domain import (
    AskingChange,
    Change,
    HistoryRead,
    NotSent,
    Queued,
    Sent,
    becomes_unread,
)
from thoth.conversations.ports import (
    Archives,
    AskingReports,
    Asks,
    Contexts,
    Deletes,
    Handles,
    PastConversations,
    Reports,
    Resumes,
    UnreadRecord,
    WorkedOn,
)

__all__ = [
    "Archive",
    "Archives",
    "Ask",
    "AskingChange",
    "AskingJobs",
    "AskingReports",
    "Asks",
    "Change",
    "Contexts",
    "Delete",
    "Deletes",
    "Handles",
    "Hearing",
    "HistoryJobs",
    "HistoryRead",
    "LoadHistory",
    "NotSent",
    "OpenPast",
    "PastConversations",
    "Queue",
    "Queued",
    "Reports",
    "Resumes",
    "SendNow",
    "Sent",
    "Stop",
    "TakeBack",
    "Unread",
    "UnreadRecord",
    "WorkedOn",
    "becomes_unread",
]
