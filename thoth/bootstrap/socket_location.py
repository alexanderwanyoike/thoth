import os
from pathlib import Path


def runtime_socket() -> Path:
    return Path(os.environ["XDG_RUNTIME_DIR"]) / "osiris" / "harness" / "box.sock"
