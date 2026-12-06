"""Separate GTK Screen process, with no service and no Engine access."""

import os
import sys
from pathlib import Path

from osiris.platform import FakeFileSystem, FakeIdentity

from tests.gtk.conftest import settle
from thoth.bootstrap.main import build
from thoth.way_in.socket_client import SocketClient


class NoCredentials(FakeFileSystem):
    def read(self, path):
        assert path.name != "service.json"
        return super().read(path)

    def exists(self, path):
        assert path.name != "service.json"
        return super().exists(path)


def main():
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=True)
    os.environ["XDG_RUNTIME_DIR"] = str(root)
    app = build(NoCredentials(), FakeIdentity(home=root / "home"))
    assert isinstance(app.client, SocketClient)
    assert app.register(None)
    try:
        app.summon()
        assert settle(lambda: app.window().get_mapped())
        assert settle(
            lambda: app.window().footer.get_text() == "Thoth is not reachable"
        )
        assert not app.window().composer.send.get_sensitive()
        assert not any(
            name in sys.modules
            for name in (
                "thoth.bootstrap.runtime",
                "thoth.engine.adapters.opencode.service",
            )
        )
        print(
            "The real Screen remained usable without the service or Engine credentials."
        )
    finally:
        app.client.close()
        app.window().destroy()
        app.quit()


if __name__ == "__main__":
    main()
