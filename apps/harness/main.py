#!/usr/bin/env python3
"""Starts Thoth's window, which is the thoth.ui package.

/usr/bin/osiris-harness runs this file from /usr/share/osiris/harness.
"""

import sys
from pathlib import Path

# /usr/bin/osiris-harness starts this file with runpy.run_path, which does not
# put its folder on the path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import find_thoth

find_thoth.put_on_path()

from thoth.bootstrap.main import main  # noqa: E402 - Thoth is on the path only now

if __name__ == "__main__":
    sys.exit(main())
