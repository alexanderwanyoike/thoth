from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from osiris.platform import HttpError

from thoth.conversations.application.kept_question import keep_sent, kept_question
from thoth.conversations.application.stills_question import with_stills
from thoth.conversations.domain import (
    Conversation,
    NoKeptCopy,
    NotSent,
    Opened,
    Sent,
    Turn,
)
from thoth.conversations.ports import AskingReports, Asks, KeptCopies
from thoth.engine import AttachmentRefused, Question
from thoth.media import VideoStills


@dataclass(frozen=True)
class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    _harness: Asks
    _reports: AskingReports
    _copies: KeptCopies
    _stills: VideoStills

    def ask(self, conversation: Conversation, turn: Turn, question: Question) -> None:
        try:
            kept = kept_question(question, self._copies, conversation.session)
            # opencode reads each file before it takes the message, so the
            # stills need last no longer than the send.
            with TemporaryDirectory(prefix="thoth-stills-") as folder:
                sendable = with_stills(
                    kept, self._harness.as_stills, self._stills, Path(folder)
                )
                session, message = self._harness.ask(
                    conversation.session,
                    sendable,
                    directory=conversation.folder,
                    opened=lambda session: self._reports.report(
                        Opened(conversation, session)
                    ),
                )
        except (HttpError, AttachmentRefused, NoKeptCopy) as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        kept_now = keep_sent(self._copies, session, message, kept)
        self._reports.report(Sent(turn, message, kept_now))
