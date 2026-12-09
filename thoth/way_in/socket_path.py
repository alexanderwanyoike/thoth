import socket
import stat
from pathlib import Path


def clear_stale_socket(path: Path, uid: int) -> None:
    try:
        original = path.lstat()
    except FileNotFoundError:
        return
    if original.st_uid != uid or not stat.S_ISSOCK(original.st_mode):
        raise FileExistsError("The service path is not an owned socket")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.2)
        try:
            probe.connect(str(path))
        except FileNotFoundError:
            return
        except ConnectionRefusedError:
            current = path.lstat()
            if (current.st_dev, current.st_ino) == (original.st_dev, original.st_ino):
                path.unlink(missing_ok=True)
                return
            raise FileExistsError("The service socket changed during startup") from None
    raise FileExistsError("The Thoth service is already running")
