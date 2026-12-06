from collections.abc import Callable
from threading import Lock

from thoth.background import off_main_loop
from thoth.glib_loop import on_main_loop


class RuntimeWork:
    def __init__(self, failed: Callable[[Exception], None]) -> None:
        self._failed = failed
        self._lock = Lock()
        self._pending = 0

    def busy(self) -> bool:
        with self._lock:
            return self._pending > 0

    def _finished(self) -> None:
        with self._lock:
            self._pending -= 1

    def run[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        with self._lock:
            self._pending += 1

        def finish(result: T) -> None:
            try:
                done(result)
            finally:
                self._finished()

        def failed(error: Exception) -> None:
            try:
                self._failed(error)
            finally:
                self._finished()

        off_main_loop(work, finish, lambda error: on_main_loop(lambda: failed(error)))
