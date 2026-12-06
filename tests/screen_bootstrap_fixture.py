"""Separate GTK Screen process, with no service and no Engine access."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from osiris.platform import FakeFileSystem, FakeIdentity, SubprocessRunner

from tests.gtk.conftest import settle, texts
from thoth.bootstrap.main import build
from thoth.way_in import rpc_client
from thoth.way_in.socket_client import SocketClient


class NoCredentials(FakeFileSystem):
    def read(self, path):
        assert path.name != "service.json"
        return super().read(path)

    def exists(self, path):
        assert path.name != "service.json"
        return super().exists(path)


def verify_online(app, root, observe=lambda _stage: None):
    folder = root / "osiris" / "harness"
    folder.mkdir(parents=True, exist_ok=True)
    runner = SubprocessRunner(sink=lambda _: None)
    version = rpc_client.VERSION
    rpc_client.VERSION = 1
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = worker.submit(
            runner.capture,
            sys.executable,
            "-m",
            "tests.screen_socket_fixture",
            str(folder),
        )
        try:
            assert settle(
                lambda: app.window().footer.get_text() == "Osiris is restarting"
            )
            assert not app.window().composer.send.get_sensitive()
            observe("version-mismatch")
            app.open_conversation("ses_1")
            assert app.session is None
            rpc_client.VERSION = version
            assert settle(
                lambda: app.engine_reached and app.session == "ses_1", seconds=5
            )
            assert settle(lambda: "Expires in 5 min" in texts(app.window()))
            assert app.window().composer.send.get_sensitive()
            observe("reconnected-card")
        finally:
            rpc_client.VERSION = version
            (folder / "stop").touch()
        assert service.result(timeout=8) == "The fake service exited."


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
        if len(sys.argv) > 2:
            verify_online(app, root)
            print(
                "The real Screen recovered from a version mismatch "
                "and drew the saved card."
            )
        else:
            print(
                "The real Screen remained usable without the service "
                "or Engine credentials."
            )
    finally:
        app.client.close()
        app.window().destroy()
        app.quit()


if __name__ == "__main__":
    main()
