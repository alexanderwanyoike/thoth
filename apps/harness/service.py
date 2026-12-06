#!/usr/bin/env python3
"""Starts the Thoth service."""

import sys
from pathlib import Path


def launch() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import find_thoth

    find_thoth.put_on_path()
    from thoth.bootstrap.service import main

    return main()


if __name__ == "__main__":
    sys.exit(launch())
