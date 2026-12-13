from dataclasses import dataclass

from thoth.conversations.ports import HistoryRecords, SentAttachments


@dataclass(frozen=True)
class PastRecords:
    """What Thoth itself recorded about each Conversation, beside the turns
    the Engine keeps."""

    log: HistoryRecords
    attachments: SentAttachments
