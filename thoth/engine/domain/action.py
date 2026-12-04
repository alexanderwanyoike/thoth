from enum import StrEnum


class Action(StrEnum):
    """What the model does, named by Osiris. Each Engine's adapter
    translates its own tool names into these; Osiris's own tools keep
    theirs (Osiris ADR 0021)."""

    READ = "read"
    EDIT = "edit"
    LIST = "list"
    FIND = "glob"
    SEARCH = "grep"
    FETCH = "webfetch"
    SEARCH_WEB = "websearch"
    COMMAND = "shell"
    #: Working on a path outside the Conversation's folder.
    OUTSIDE_FOLDER = "external_directory"
    SUBAGENT = "subagent"
    #: Updating the answer's task list.
    TASKS = "todowrite"
    QUESTION = "question"
    SKILL = "skill"
