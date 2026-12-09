from dataclasses import dataclass
from datetime import datetime

from thoth.log import Change
from thoth.proposals import Proposal


@dataclass(frozen=True)
class QuestionRecord:
    index: int | None
    asked_at: datetime | None
    changes: list[Change]
    proposals: list[Proposal]
