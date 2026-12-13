"""The conversations module's data."""

from thoth.conversations.domain.admin_closed import AdminClosed
from thoth.conversations.domain.admin_opened import AdminOpened
from thoth.conversations.domain.answer_recorded import AnswerRecorded
from thoth.conversations.domain.answer_state import State
from thoth.conversations.domain.change import Change
from thoth.conversations.domain.conversation import Conversation
from thoth.conversations.domain.conversation_refreshed import ConversationRefreshed
from thoth.conversations.domain.form_resolved import FormResolved
from thoth.conversations.domain.form_submitting import FormSubmitting
from thoth.conversations.domain.history_read import HistoryRead
from thoth.conversations.domain.media_type import NOT_ATTACHABLE, media_type_of
from thoth.conversations.domain.move_not_allowed import MoveNotAllowed
from thoth.conversations.domain.no_kept_copy import NoKeptCopy
from thoth.conversations.domain.not_sent import NotSent
from thoth.conversations.domain.notice import Notice, notice_of
from thoth.conversations.domain.opened import Opened
from thoth.conversations.domain.panel_read import PanelRead
from thoth.conversations.domain.queued import Queued
from thoth.conversations.domain.reference_refused import ReferenceRefused
from thoth.conversations.domain.saved_project import SavedProject
from thoth.conversations.domain.saved_projects import SavedProjects
from thoth.conversations.domain.sent import Sent
from thoth.conversations.domain.turn import Turn
from thoth.conversations.domain.unread import becomes_unread
from thoth.conversations.domain.waiting import Waiting
from thoth.conversations.domain.workspace_location import WorkspaceLocation

#: What asking reports, for the window to show.
AskingChange = Opened | Sent | NotSent | Queued

__all__ = [
    "NOT_ATTACHABLE",
    "AdminClosed",
    "AdminOpened",
    "AnswerRecorded",
    "AskingChange",
    "Change",
    "Conversation",
    "ConversationRefreshed",
    "FormResolved",
    "FormSubmitting",
    "HistoryRead",
    "MoveNotAllowed",
    "NoKeptCopy",
    "NotSent",
    "Notice",
    "Opened",
    "PanelRead",
    "Queued",
    "ReferenceRefused",
    "SavedProject",
    "SavedProjects",
    "Sent",
    "State",
    "Turn",
    "Waiting",
    "WorkspaceLocation",
    "becomes_unread",
    "media_type_of",
    "notice_of",
]
