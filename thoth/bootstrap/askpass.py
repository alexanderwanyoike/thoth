"""Builds the askpass helper that sudo runs with -A (ADR 0018) and runs it.
The launcher in apps/harness calls main()."""

import sys

from osiris.platform import ProcFs

from thoth.ui.askpass import answer


def main() -> int:
    return answer(ProcFs(), sys.argv[1] if len(sys.argv) > 1 else "")
