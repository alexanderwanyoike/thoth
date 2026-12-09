import socket
import time
from select import select


def write_before(connection: socket.socket, data: bytes, deadline: float) -> None:
    remaining = memoryview(data)
    while remaining:
        timeout = deadline - time.monotonic()
        if timeout <= 0 or not select([], [connection], [], timeout)[1]:
            raise TimeoutError("Thoth did not accept the request in time")
        try:
            sent = connection.send(remaining, socket.MSG_DONTWAIT)
        except BlockingIOError:
            continue
        if sent == 0:
            raise ConnectionError("Thoth is not reachable")
        remaining = remaining[sent:]
