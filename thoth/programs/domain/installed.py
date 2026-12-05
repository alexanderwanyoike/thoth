"""Whether a Program's latest commit is what is installed."""

from enum import Enum


class Installed(Enum):
    NOT_INSTALLED = "not installed"
    OUT_OF_DATE = "out of date"
    UP_TO_DATE = "up to date"
