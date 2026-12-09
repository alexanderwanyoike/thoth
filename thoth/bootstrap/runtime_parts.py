from dataclasses import dataclass

from thoth.bootstrap.admin_object import AdminObject
from thoth.conversations import ConversationNotices, LiveConversations
from thoth.loop_work import LoopWork
from thoth.way_in import Client


@dataclass(frozen=True)
class Runtime:
    client: Client
    admin: AdminObject
    live: LiveConversations
    notices: ConversationNotices
    work: LoopWork
