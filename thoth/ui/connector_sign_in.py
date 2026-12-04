"""Signing in to an MCP server from its row on the Connectors page."""

from collections.abc import Callable
from dataclasses import dataclass

from thoth.accounts import SignIn, SignInState


@dataclass(frozen=True)
class ConnectorSignIn:
    """``begin`` starts a sign-in through the Engine's integration, the
    page it gives opens with ``open_page``, and ``state`` says how far it
    has got."""

    begin: Callable[[str], SignIn]
    state: Callable[[SignIn], SignInState]
    open_page: Callable[[str], None]
