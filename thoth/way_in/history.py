from pathlib import Path
from typing import Literal

from thoth.engine import Past
from thoth.status import Status
from thoth.way_in.typed_form import TypedForm


class HistoryForm(TypedForm[Literal["history_entry"]]):
    session: str
    title: str
    directory: str
    updated: float
    engine: str
    status: str | None


def encode_history(past: Past, status: Status | None) -> HistoryForm:
    return {
        "type": "history_entry",
        "session": past.session,
        "title": past.title,
        "directory": str(past.directory),
        "updated": past.updated,
        "engine": past.engine,
        "status": status.value if status is not None else None,
    }


def decode_history(form: HistoryForm) -> tuple[Past, Status | None]:
    return (
        Past(
            form["session"],
            form["title"],
            Path(form["directory"]),
            form["updated"],
            form["engine"],
        ),
        Status(form["status"]) if form["status"] is not None else None,
    )
