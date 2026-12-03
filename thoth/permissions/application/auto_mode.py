from thoth.engine import Reply, ToolRequested
from thoth.permissions.domain import Allowed
from thoth.permissions.ports import Logs, Replies


class AutoMode:
    """Allows each request once, without asking (CONTEXT.md)."""

    def __init__(self, replies: Replies, log: Logs) -> None:
        self._replies = replies
        self._log = log

    def request(self, requested: ToolRequested) -> Allowed:
        session = requested.session
        self._replies.reply(session, requested.request, Reply.ONCE, "")
        self._log.write(
            "allowed",
            session=session,
            action=requested.action,
            resources=list(requested.resources),
            by="auto mode",
        )
        return Allowed(session, requested.action, requested.resources, requested.call)
