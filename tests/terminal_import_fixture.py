import os
import sys
from importlib import import_module
from pathlib import Path


def no_credentials(event, args):
    if event == "open" and args:
        path = args[0]
        if (
            isinstance(path, (str, bytes))
            and Path(os.fsdecode(path)).name == "service.json"
        ):
            raise AssertionError("The terminal Screen must not read Engine credentials")


sys.addaudithook(no_credentials)
terminal = import_module("thoth.bootstrap.terminal")
exit_code = terminal.main(sys.argv[1:])
assert not any(
    name.startswith(
        ("gi.repository.Gtk", "gi.repository.Gdk", "gi.repository.Adw", "thoth.ui")
    )
    for name in sys.modules
)
assert "thoth.bootstrap.runtime" not in sys.modules
assert "thoth.engine.adapters.opencode.service" not in sys.modules
sys.exit(exit_code)
