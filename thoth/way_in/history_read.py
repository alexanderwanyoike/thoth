from pathlib import Path
from typing import Literal, TypedDict

from thoth.conversations import HistoryRead, SavedProject, SavedProjects
from thoth.status import Status
from thoth.way_in.history import HistoryForm, decode_history, encode_history
from thoth.way_in.typed_form import TypedForm


class SavedProjectForm(TypedDict):
    name: str
    folder: str
    made: str


class HistoryReadForm(TypedForm[Literal["history_read"]]):
    items: list[HistoryForm]
    moved: list[str]
    projects: list[SavedProjectForm]
    hidden: list[str]


def encode_history_read(
    read: HistoryRead, statuses: dict[str, Status]
) -> HistoryReadForm:
    return {
        "type": "history_read",
        "items": [
            encode_history(past, statuses.get(past.session)) for past in read.pasts
        ],
        "moved": sorted(read.moved),
        "projects": [
            {"name": saved.name, "folder": str(saved.folder), "made": saved.made}
            for saved in read.projects.projects
        ],
        "hidden": sorted(str(folder) for folder in read.projects.hidden),
    }


def decode_history_read(form: HistoryReadForm) -> HistoryRead:
    return HistoryRead(
        [decode_history(past)[0] for past in form["items"]],
        frozenset(form["moved"]),
        SavedProjects(
            tuple(
                SavedProject(saved["name"], Path(saved["folder"]), saved["made"])
                for saved in form["projects"]
            ),
            frozenset(Path(folder) for folder in form["hidden"]),
        ),
    )


def decode_history_statuses(form: HistoryReadForm) -> dict[str, Status]:
    statuses: dict[str, Status] = {}
    for item in form["items"]:
        past, status = decode_history(item)
        if status is not None:
            statuses[past.session] = status
    return statuses
