"""Actual GTK Screen which can close or be killed while the service waits."""

import os
import sys
from pathlib import Path

from osiris.platform import FakeIdentity

from tests.gtk.conftest import settle, texts
from tests.screen_bootstrap_fixture import NoCredentials
from thoth.bootstrap.main import build


def main():
    root = Path(sys.argv[1])
    mode = sys.argv[2]
    os.environ["XDG_RUNTIME_DIR"] = str(root.parents[1])
    app = build(NoCredentials(), FakeIdentity(home=root / "home"))
    assert app.register(None)
    try:
        app.summon()
        assert settle(lambda: app.engine_reached, seconds=10)
        app.open_conversation("ses_prior")
        assert settle(
            lambda: app.session == "ses_prior" and "Name" in texts(app.window())
        )
        assert "thoth.bootstrap.runtime" not in sys.modules
        assert "thoth.engine.adapters.opencode.service" not in sys.modules
        (root / "screen.pid").write_text(str(os.getpid()))
        if mode == "close":
            app.close_drawer()
            assert settle(lambda: not app.drawer_open)
            (root / "screen-closed").touch()
        (root / "screen-ready").touch()
        assert settle(lambda: (root / "screen-stop").exists(), seconds=12)
    finally:
        app.client.close()
        app.window().destroy()
        app.quit()


if __name__ == "__main__":
    main()
