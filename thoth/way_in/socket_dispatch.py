from collections.abc import Callable
from dataclasses import replace

from thoth.glib_loop import call_on_main_loop
from thoth.way_in.area_routes import (
    accounts_routes,
    auto_mode_routes,
    connectors_routes,
    media_routes,
    programs_routes,
    rules_routes,
    skills_routes,
    workspace_routes,
)
from thoth.way_in.client import Client
from thoth.way_in.core_routes import core_routes
from thoth.way_in.rpc_message import Message, RpcFailure
from thoth.way_in.service_cards import ServiceCards
from thoth.way_in.service_questions import ServiceQuestions
from thoth.way_in.service_reports import ServiceReports

OWNER_CALLS = frozenset(
    {
        "cards.answer_admin",
        "cards.expire_admin",
        "history.conversation",
        "history.statuses",
        "screen.show",
        "screen.live",
        "screen.unread",
        "engine.state",
        "programs.state",
        "programs.any_busy",
        "accounts.settings",
        "workspace.location",
    }
)


class SocketDispatch:
    def __init__(self, client: Client, emit: Callable[[str, Message], None]) -> None:
        questions = ServiceQuestions(client, emit)
        cards = ServiceCards(client)
        reports = ServiceReports(client, emit)
        routes = (
            core_routes(client, questions, cards)
            | accounts_routes(client)
            | auto_mode_routes(client)
            | connectors_routes(client)
            | media_routes(client)
            | programs_routes(client)
            | rules_routes(client)
            | skills_routes(client)
            | workspace_routes(client)
        )
        self._routes = {
            method: replace(
                route, on_main=call_on_main_loop, owner=method in OWNER_CALLS
            )
            for method, route in routes.items()
        }
        client.subscribe_asking(questions.changed)
        client.subscribe_changes(reports.changed)
        client.programs.subscribe(reports.program)
        client.engine.subscribe(reports.engine)

    def call(self, method: str, params: Message) -> object:
        route = self._routes.get(method)
        if route is None:
            return RpcFailure(-32601, "Method not found")
        return route.invoke(params)
