from enum import Enum


class BackOutcome(Enum):
    WENT_BACK = "went back"
    #: Outside a git repository the files cannot be put back.
    NOT_RESTORABLE = "not restorable"
    STILL_ANSWERING = "still answering"
    FAILED = "failed"
