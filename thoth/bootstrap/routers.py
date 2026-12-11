"""The routers that put every Engine behind one Engine and one Accounts."""

from thoth.accounts.application.accounts_router import AccountsRouter
from thoth.bootstrap.engine_link import Connection
from thoth.engine.application.engine_router import EngineRouter


def routers(name: str, stand_in: Connection) -> tuple[EngineRouter, AccountsRouter]:
    """Both routers, with the stand-in answering for the Engine ``name``
    until it connects."""
    engines, accounts = EngineRouter(), AccountsRouter()
    engines.use(name, stand_in.engine)
    accounts.use(name, stand_in.accounts)
    return engines, accounts
