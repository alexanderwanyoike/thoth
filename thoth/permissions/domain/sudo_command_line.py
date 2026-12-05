"""A sudo command line, read as sudo reads it, into the request it makes."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePosixPath

from thoth.permissions.domain.admin_request import AdminRequest

#: sudo's options that take a value (sudo 1.9.17, ``sudo -h``), short and long.
#: ``-h`` takes one only when it is attached, as ``-hhost``.
_SHORT_WITH_VALUE = frozenset("aCcDgpRrTtUu")

_LONG_WITH_VALUE = {
    "auth-type": "a",
    "close-from": "C",
    "login-class": "c",
    "chdir": "D",
    "group": "g",
    "prompt": "p",
    "chroot": "R",
    "role": "r",
    "command-timeout": "T",
    "type": "t",
    "other-user": "U",
    "user": "u",
}

_LONG_FLAGS = {"shell": "s", "login": "i", "edit": "e"}


class _Options:
    """sudo's options, read as sudo reads them: up to the first argument that
    is not one, or ``--``."""

    def __init__(self, arguments: Sequence[str]) -> None:
        self._arguments = arguments
        self.values: dict[str, str] = {}
        self.at = 0

    def read(self) -> None:
        while self.at < len(self._arguments):
            argument = self._arguments[self.at]
            self.at += 1
            if argument == "--":
                return
            if argument.startswith("--"):
                self._long(argument[2:])
            elif argument.startswith("-") and argument != "-":
                self._short(argument[1:])
            else:
                self.at -= 1
                return

    def _next(self) -> str:
        value = self._arguments[self.at] if self.at < len(self._arguments) else ""
        self.at += 1
        return value

    def _long(self, option: str) -> None:
        name, given, value = option.partition("=")
        if name in _LONG_WITH_VALUE:
            self.values[_LONG_WITH_VALUE[name]] = value if given else self._next()
        elif name in _LONG_FLAGS:
            self.values.setdefault(_LONG_FLAGS[name], "")

    def _short(self, bundle: str) -> None:
        for index, flag in enumerate(bundle):
            attached = bundle[index + 1 :]
            if flag in _SHORT_WITH_VALUE or (flag == "h" and attached):
                self.values[flag] = attached or self._next()
                return
            self.values.setdefault(flag, "")


def request_of(cmdline: Sequence[str]) -> AdminRequest:
    """What the sudo with this command line will run."""
    arguments = list(cmdline[1:])
    options = _Options(arguments)
    options.read()
    command = tuple(arguments[options.at :])
    if "e" in options.values or PurePosixPath(cmdline[0]).name == "sudoedit":
        command = ("sudoedit", *command)
    return AdminRequest(
        command=command,
        user=options.values.get("u") or "root",
        shell=bool({"s", "i"} & options.values.keys()),
    )
