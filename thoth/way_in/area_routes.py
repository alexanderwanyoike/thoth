from pathlib import Path

from thoth.connectors import Connector
from thoth.engine import ModelRef
from thoth.proposals import Proposal
from thoth.saved_rules import SavedRule
from thoth.way_in.client import Client
from thoth.way_in.route import Route


def accounts_routes(client: Client) -> dict[str, Route]:
    return {
        "accounts.providers": Route(client.accounts.providers, ()),
        "accounts.connect_key": Route(client.accounts.connect_key, (str, str)),
        "accounts.start_sign_in": Route(client.accounts.start_sign_in, (str, str)),
        "accounts.sign_in_state": Route(client.accounts.sign_in_state, (str, str)),
        "accounts.finish_sign_in": Route(
            client.accounts.finish_sign_in, (str, str, str | None)
        ),
        "accounts.connector_sign_in": Route(client.accounts.connector_sign_in, (str,)),
        "accounts.models": Route(client.accounts.models, ()),
        "accounts.settings": Route(client.accounts.settings, ()),
        "accounts.choose_model": Route(
            client.accounts.choose_model, (str | None, ModelRef)
        ),
    }


def embeds_routes(client: Client) -> dict[str, Route]:
    return {
        "embeds.fetched": Route(client.embeds.fetched, (str,)),
        "embeds.allowed": Route(client.embeds.allowed, (str,)),
        "embeds.allow": Route(client.embeds.allow, (str,)),
    }


def media_routes(client: Client) -> dict[str, Route]:
    return {
        "media.connected": Route(client.accounts.media.connected, ()),
        "media.save_key": Route(client.accounts.media.save_key, (str,)),
        "media.remove_key": Route(client.accounts.media.remove_key, ()),
        "media.limit": Route(client.accounts.media.limit, ()),
        "media.set_limit": Route(client.accounts.media.set_limit, (int | None,)),
    }


def programs_routes(client: Client) -> dict[str, Route]:
    return {
        "programs.state": Route(client.programs.state, (str,)),
        "programs.any_busy": Route(client.programs.any_busy, ()),
        "programs.try_program": Route(client.programs.try_program, (str,)),
        "programs.launched": Route(client.programs.launched, (str, str, str | None)),
        "programs.install": Route(client.programs.install, (str,)),
        "programs.fix": Route(client.programs.fix, (str, str)),
        "programs.read": Route(client.programs.read, (tuple[tuple[str, str], ...],)),
    }


def skills_routes(client: Client) -> dict[str, Route]:
    return {
        "skills.skills": Route(client.skills.skills, (Path,)),
        "skills.choice": Route(client.skills.choice, (str,)),
        "skills.offered": Route(client.skills.offered, (Path,)),
        "skills.choose": Route(client.skills.choose, (str, str)),
        "skills.origin": Route(client.skills.origin, (str, Path)),
        "skills.keep": Route(client.skills.keep, (Proposal,)),
        "skills.decline": Route(client.skills.decline, (Proposal,)),
        "skills.decided": Route(client.skills.decided, (str,)),
    }


def connectors_routes(client: Client) -> dict[str, Route]:
    return {
        "connectors.read": Route(client.connectors.read, ()),
        "connectors.save": Route(client.connectors.save, (Connector,)),
        "connectors.remove": Route(client.connectors.remove, (str,)),
        "connectors.states": Route(client.connectors.states, (Path,)),
        "connectors.offered": Route(client.connectors.offered, (Path,)),
    }


def rules_routes(client: Client) -> dict[str, Route]:
    return {
        "rules.rules": Route(client.rules.rules, ()),
        "rules.remove": Route(client.rules.remove, (SavedRule,)),
    }


def attachments_routes(client: Client) -> dict[str, Route]:
    return {"attachments.keep": Route(client.attachments.keep, (Path, str))}


def auto_mode_routes(client: Client) -> dict[str, Route]:
    return {
        "auto_mode.enabled": Route(client.auto_mode.enabled, ()),
        "auto_mode.set": Route(lambda on: client.auto_mode.set(on=on), (bool,)),
    }


def workspace_routes(client: Client) -> dict[str, Route]:
    return {
        "workspace.location": Route(
            client.workspace.location, (str | None, Path | None)
        ),
        "workspace.panel": Route(client.workspace.panel, (str | None, Path | None)),
        "workspace.canvas": Route(client.workspace.canvas, (str | None, Path | None)),
        "workspace.programs": Route(client.workspace.programs, ()),
        "workspace.files": Route(client.workspace.files, (str | Path,)),
        "workspace.label_of": Route(client.workspace.label_of, (str,)),
    }
