#!/usr/bin/env python3
"""Starts the askpass helper sudo runs with -A (ADR 0018), from thoth.bootstrap.

/usr/lib/osiris/askpass runs this file from /usr/share/osiris/harness.
"""

import sys
from pathlib import Path

# /usr/lib/osiris/askpass starts this file with runpy.run_path, which does not
# put its folder on the path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import find_thoth

find_thoth.put_on_path()

from thoth.bootstrap.askpass import main

if __name__ == "__main__":
    sys.exit(main())
