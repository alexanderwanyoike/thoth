"""The routers that put every Engine behind one Engine and one Accounts."""

from thoth.accounts.application.accounts_router import AccountsRouter
from thoth.bootstrap.engine_link import Connection
from thoth.conversations.ports import Logs
from thoth.engine.application.engine_router import EngineRouter


def routers(
    name: str, stand_in: Connection, log: Logs
) -> tuple[EngineRouter, AccountsRouter]:
    """Both routers, with the stand-in answering for the Engine ``name``
    until it connects. A call a plan Engine refuses is written to ``log``."""
    engines = EngineRouter(
        lambda *, call, engine, caller: log.write(
            "plan_refused", call=call, engine=engine, caller=caller
        )
    )
    accounts = AccountsRouter()
    engines.use(name, stand_in.engine)
    accounts.use(name, stand_in.accounts)
    return engines, accounts
