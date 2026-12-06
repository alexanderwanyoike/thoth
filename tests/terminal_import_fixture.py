import sys

from thoth.bootstrap.terminal import main

exit_code = main(sys.argv[1:])
assert not any(
    name.startswith(
        ("gi.repository.Gtk", "gi.repository.Gdk", "gi.repository.Adw", "thoth.ui")
    )
    for name in sys.modules
)
assert "thoth.bootstrap.runtime" not in sys.modules
assert "thoth.engine.adapters.opencode.service" not in sys.modules
sys.exit(exit_code)
