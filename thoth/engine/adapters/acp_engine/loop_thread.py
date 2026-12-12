"""One asyncio loop on its own thread: the ACP library is asyncio, and the
rest of Thoth is threads and the GLib main loop."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Coroutine
from concurrent.futures import Future
from typing import Any


class LoopThread:
    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, name="acp", daemon=True
        )
        self._thread.start()
        #: Held while work is handed over, so none is handed over once the
        #: loop has stopped.
        self._handing = threading.Lock()
        self._stopped = False

    def call[T](self, work: Coroutine[Any, Any, T], seconds: float | None = None) -> T:
        """Run ``work`` on the loop and wait for its result, for ``seconds``
        at most when given."""
        return self.submit(work, seconds).result()

    def submit[T](
        self, work: Coroutine[Any, Any, T], seconds: float | None = None
    ) -> Future[T]:
        """Run ``work`` on the loop without waiting for it."""
        with self._handing:
            if self._stopped:
                work.close()
                raise RuntimeError("the ACP loop has stopped")
            return asyncio.run_coroutine_threadsafe(
                asyncio.wait_for(work, seconds), self._loop
            )

    def stop(self) -> None:
        """Stop the loop; work handed over before it ends cancelled, as
        ``asyncio.run`` ends its own, so no caller waits on it forever."""
        with self._handing:
            self._stopped = True
        # Cancelled on the loop's own thread: from another thread, all_tasks
        # sees none of its tasks.
        asyncio.run_coroutine_threadsafe(_cancelled(), self._loop).result()
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join()
        self._loop.run_until_complete(self._loop.shutdown_default_executor())
        self._loop.close()


async def _cancelled() -> None:
    """Cancel every other task, those handed over last included, and wait
    for them to end."""
    await asyncio.sleep(0)
    left = asyncio.all_tasks() - {asyncio.current_task()}
    for task in left:
        task.cancel()
    await asyncio.gather(*left, return_exceptions=True)
