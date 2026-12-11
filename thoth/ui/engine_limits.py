"""Why the window leaves out what a Conversation's Engine cannot do."""

from thoth.engine import Abilities

GO_BACK = (
    "This Engine cannot put files back, so a question cannot be edited or tried again."
)

SHOW_CHANGES = "This Engine does not say which files it changed."


def cannot_go_back(abilities: Abilities) -> str:
    return "" if abilities.go_back else GO_BACK
