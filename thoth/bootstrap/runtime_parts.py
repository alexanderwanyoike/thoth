from dataclasses import dataclass

from thoth.bootstrap.admin_object import AdminObject
from thoth.bootstrap.runtime_work import RuntimeWork
from thoth.conversations import ConversationNotices, LiveConversations
from thoth.way_in import Client


@dataclass(frozen=True)
class Runtime:
    client: Client
    admin: AdminObject
    live: LiveConversations
    notices: ConversationNotices
    work: RuntimeWork
