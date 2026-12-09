"""What a Conversation is told of."""

from thoth.conversations.domain.admin_closed import AdminClosed
from thoth.conversations.domain.admin_opened import AdminOpened
from thoth.conversations.domain.answer_recorded import AnswerRecorded
from thoth.conversations.domain.conversation_refreshed import ConversationRefreshed
from thoth.conversations.domain.form_resolved import FormResolved
from thoth.conversations.domain.form_submitting import FormSubmitting
from thoth.engine import Event
from thoth.permissions import Decision

#: What a Conversation is told of. It is an Engine event, or the Harness's
#: decision on one.
Change = (
    Event
    | Decision
    | AnswerRecorded
    | ConversationRefreshed
    | FormResolved
    | FormSubmitting
    | AdminClosed
    | AdminOpened
)
