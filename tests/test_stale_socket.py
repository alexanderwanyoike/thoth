import os
import socket

import pytest

from thoth.way_in.socket_path import clear_stale_socket


def test_stale_socket_is_removed_but_an_active_service_is_preserved(tmp_path) -> None:
    path = tmp_path / "box.sock"
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(path))
        listener.listen()
        with pytest.raises(FileExistsError, match="already"):
            clear_stale_socket(path, os.getuid())
        assert path.exists()
    clear_stale_socket(path, os.getuid())
    assert not path.exists()
    clear_stale_socket(path, os.getuid())


def test_a_non_socket_or_another_users_socket_is_not_removed(tmp_path) -> None:
    path = tmp_path / "box.sock"
    path.write_text("existing file")
    with pytest.raises(FileExistsError):
        clear_stale_socket(path, os.getuid())
    assert path.read_text() == "existing file"
    path.unlink()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(path))
    with pytest.raises(FileExistsError):
        clear_stale_socket(path, os.getuid() + 1)
    assert path.exists()
