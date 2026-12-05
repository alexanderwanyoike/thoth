from enum import StrEnum


class Action(StrEnum):
    """What the model does, named by Osiris. Each Engine's adapter
    translates its own tool names into these; Osiris's own tools keep
    theirs (Osiris ADR 0021)."""

    READ = "read"
    EDIT = "edit"
    LIST = "list"
    FIND = "find"
    SEARCH = "search"
    FETCH = "fetch"
    SEARCH_WEB = "search_web"
    COMMAND = "command"
    #: Working on a path outside the Conversation's folder.
    OUTSIDE_FOLDER = "outside_folder"
    SUBAGENT = "subagent"
    #: Updating the answer's task list.
    TASKS = "tasks"
    QUESTION = "question"
    SKILL = "skill"
