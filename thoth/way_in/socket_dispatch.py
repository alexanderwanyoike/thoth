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
from thoth.way_in.route import Route
from thoth.way_in.rpc_message import Message, RpcFailure
from thoth.way_in.screen_routes import screen_routes
from thoth.way_in.screen_subscriptions import Presence, ScreenSubscriptions
from thoth.way_in.service_cards import ServiceCards
from thoth.way_in.service_questions import ServiceQuestions
from thoth.way_in.service_reports import ScopedEmit, ServiceReports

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
    def __init__(
        self, client: Client, emit: ScopedEmit, *, presence: Presence | None = None
    ) -> None:
        self._subscriptions = ScreenSubscriptions(
            presence
            or (
                lambda _screen, session, visible: client.screen.show(
                    session, visible=visible
                )
            ),
            lambda screen, session: reports.show(screen, session),
            lambda session: reports.history_changed(session),
        )
        reports = ServiceReports(client, emit, self._subscriptions.following)
        self._questions = questions = ServiceQuestions(client, emit, reports.refreshed)
        self._screens: dict[str, dict[str, Route]] = {}
        cards = ServiceCards(client)
        routes = (
            core_routes(client, cards, reports)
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

    def connected(self, screen: str) -> None:
        self._subscriptions.connected(screen)
        self._screens[screen] = {
            method: replace(
                route, on_main=call_on_main_loop, owner=method in OWNER_CALLS
            )
            for method, route in screen_routes(
                screen, self._subscriptions, self._questions
            ).items()
        }

    def disconnected(self, screen: str) -> None:
        self._subscriptions.disconnected(screen)
        self._screens.pop(screen, None)

    def call(self, screen: str, method: str, params: Message) -> object:
        route = self._screens.get(screen, {}).get(method) or self._routes.get(method)
        if route is None:
            return RpcFailure(-32601, "Method not found")
        return route.invoke(params)
