"""The actual Screen, started on demand by a test D-Bus service file."""

import sys
from pathlib import Path

from gi.repository import GLib
from osiris.platform import FakeIdentity

from tests.gtk.conftest import texts
from tests.screen_bootstrap_fixture import NoCredentials
from thoth.bootstrap.main import build


def main():
    root = Path(sys.argv[1])
    app = build(NoCredentials(), FakeIdentity(home=root / "home"))

    def shown():
        if app.drawer is None or app.session != "ses_1":
            return True
        if "Expires in 5 min" not in texts(app.window()):
            return True
        (root / "screen-opened").write_text(app.session)
        app.quit()
        return False

    def timeout():
        app.quit()
        return False

    GLib.timeout_add(50, shown)
    GLib.timeout_add_seconds(10, timeout)
    return app.run(["osiris-harness", "--gapplication-service"])


if __name__ == "__main__":
    sys.exit(main())
