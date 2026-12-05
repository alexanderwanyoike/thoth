"""Which processes may ask for the admin password: the genuine sudo behind
the helper, and whether it runs for the Engine (ADR 0018)."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from osiris.platform.processes import Process, Processes

from thoth.permissions.domain import HELPER_ARGV, SHELLS

_SYSTEM_PYTHON = re.compile(r"/usr/bin/python3(?:\.\d+)?")


def _is_sudo(process: Process) -> bool:
    """The person cannot read a set-uid program's executable, so sudo is known
    by its name and by running as root; only a set-uid program can make a
    process of theirs root, and of those only sudo runs a helper before it has
    a password."""
    return process.name == "sudo" and process.euid == 0


def asking_sudo(processes: Processes, helper: int) -> Process | None:
    """The sudo that started the helper ``helper``, if it is a genuine one
    running as root for the same person; None means refuse."""
    found = processes.get(helper)
    if found is None or found.euid == 0:
        return None
    parent = processes.get(found.parent)
    if parent is None or not _is_sudo(parent) or parent.uid != found.uid:
        return None
    return parent


def caller_sudo(processes: Processes, caller: int, *, uid: int) -> Process | None:
    """The genuine sudo behind ``caller``, if the caller is the helper it
    started for the account ``uid``; None means refuse.

    A process can rewrite its own command line, so the check that holds is the
    parent: only sudo, as root, starts the helper; the rest turns away other
    programs sudo was pointed at.
    """
    found = processes.get(caller)
    if (
        found is None
        or found.tracer != 0
        or found.uid != uid
        or found.cmdline[: len(HELPER_ARGV)] != HELPER_ARGV
        or not _SYSTEM_PYTHON.fullmatch(found.exe or "")
    ):
        return None
    return asking_sudo(processes, caller)


#: Further up than any real chain of parents, so a cycle cannot hang the search.
_DEEPEST = 64


def descends_from(processes: Processes, pid: int, ancestor: int | None) -> bool:
    """Whether ``ancestor`` is among ``pid``'s parents."""
    if ancestor is None:
        return False
    found = processes.get(pid)
    for _ in range(_DEEPEST):
        if found is None or found.parent <= 1:
            return False
        if found.parent == ancestor:
            return True
        found = processes.get(found.parent)
    return False


def asking_program(processes: Processes, sudo: Process) -> str:
    """What to call the program that ran ``sudo``: the nearest of its parents
    that is not a shell."""
    found = processes.get(sudo.parent)
    for _ in range(_DEEPEST):
        if found is None:
            break
        named = PurePosixPath(found.cmdline[0]).name if found.cmdline else found.name
        if named.lstrip("-") not in SHELLS:
            return named
        found = processes.get(found.parent)
    return "an unknown program"
