"""What an Osiris action works on, in Osiris's own words."""

from __future__ import annotations

from dataclasses import dataclass

from thoth.engine.domain.tasks import Task


@dataclass(frozen=True)
class ActionFields:
    """Filled by the Engine's adapter from the tool's input, so nothing above
    the adapter reads an Engine's own input keys. A field the tool does not
    give is empty."""

    command: str = ""
    path: str = ""
    pattern: str = ""
    url: str = ""
    query: str = ""
    #: The subagent a step hands work to.
    agent: str = ""
    #: An edit's text as it was, and as it becomes; a new file has only the latter.
    old_text: str = ""
    new_text: str = ""
    #: An edit given as a patch, in the ``*** Update File:`` form.
    patch: str = ""
    tasks: tuple[Task, ...] = ()
