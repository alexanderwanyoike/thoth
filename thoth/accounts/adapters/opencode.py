"""The opencode Engine's Providers, as the accounts module uses them."""

from __future__ import annotations

from typing import Any, Protocol

from osiris.platform import HttpClient

from thoth.accounts import Method, ModelInfo, Provider, SignIn, SignInState
from thoth.engine import ModelRef


class ServiceAddress(Protocol):
    """Where the opencode service listens, and how to sign each request."""

    @property
    def url(self) -> str: ...

    def headers(self) -> dict[str, str]: ...


class OpencodeAccounts:
    def __init__(self, http: HttpClient, service: ServiceAddress) -> None:
        self._http = http
        self._service = service

    def _request(self, method: str, path: str, body: object | None = None) -> Any:
        return self._http.request(
            method, self._service.url + path, body=body, headers=self._service.headers()
        )

    def providers(self) -> list[Provider]:
        reply: Any = self._request("GET", "/api/integration")
        # An MCP server's sign-in is listed too; it belongs to its connector.
        return [
            _provider(entry)
            for entry in reply["data"]
            if (entry.get("metadata") or {}).get("source") != "mcp"
        ]

    def connect_key(self, provider: str, key: str) -> None:
        self._request("POST", f"/api/integration/{provider}/connect/key", {"key": key})

    def start_sign_in(self, provider: str, method: str) -> SignIn:
        reply: Any = self._request(
            "POST", f"/api/integration/{provider}/connect/oauth", {"methodID": method}
        )
        attempt = reply["data"]
        return SignIn(
            provider=provider,
            attempt=attempt["attemptID"],
            url=attempt["url"],
            instructions=attempt["instructions"],
            needs_code=attempt["mode"] == "code",
        )

    def connector_sign_in(self, integration: str) -> SignIn:
        """Start signing in to an MCP server, by the sign-in page it offers."""
        reply: Any = self._request("GET", f"/api/integration/{integration}")
        method = next(m for m in reply["data"]["methods"] if m["type"] == "oauth")
        return self.start_sign_in(integration, method["id"])

    def sign_in_state(self, provider: str, attempt: str) -> SignInState:
        reply: Any = self._request(
            "GET", f"/api/integration/{provider}/connect/oauth/{attempt}"
        )
        data = reply["data"]
        return SignInState(data["status"], data.get("message", ""))

    def finish_sign_in(self, provider: str, attempt: str, code: str | None) -> None:
        self._request(
            "POST",
            f"/api/integration/{provider}/connect/oauth/{attempt}/complete",
            {"code": code},
        )

    def models(self) -> list[ModelInfo]:
        reply: Any = self._request("GET", "/api/model")
        return [
            ModelInfo(
                ModelRef(entry["providerID"], entry["id"]),
                entry["name"],
                (entry.get("limit") or {}).get("context", 0),
                entry.get("family", ""),
                tuple(variant["id"] for variant in entry.get("variants", [])),
            )
            for entry in reply["data"]
        ]


def _offered(method: dict[str, Any]) -> bool:
    # An environment variable is not something a person can set from a
    # sign-in page, so only keys and OAuth are offered; methods opencode
    # itself marks as legacy are left out, and so is OAuth with no id,
    # because a sign-in starts by that id.
    if method.get("label", "").endswith("(legacy)"):
        return False
    return method["type"] == "key" or (
        method["type"] == "oauth" and method.get("id") is not None
    )


def _provider(entry: dict[str, Any]) -> Provider:
    methods = tuple(
        Method(
            id=method.get("id"),
            kind=method["type"],
            label=method.get("label", "API key"),
        )
        for method in entry["methods"]
        if _offered(method)
    )
    problems = [_problem(connection) for connection in entry["connections"]]
    connected = None in problems
    return Provider(
        id=entry["id"],
        name=entry["name"],
        methods=methods,
        connected=connected,
        needs_sign_in=problems[0] if problems and not connected else None,
    )


def _problem(connection: dict[str, Any]) -> str | None:
    """Why a connection needs signing in again, or None while it works."""
    status: dict[str, str] = connection.get("status") or {}
    return status.get("message", "") if status.get("status") == "needs_auth" else None
