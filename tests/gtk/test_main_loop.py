"""The GLib adapter hands each report to every subscriber, in the order they
subscribed, on GTK's main loop, whichever thread reported it."""

import threading
from collections.abc import Callable

from thoth.engine import Finished
from thoth.ui.main_loop import MainLoopReports

from .conftest import settle


def test_a_report_reaches_each_subscriber_once_on_the_main_loop() -> None:
    reports = MainLoopReports()
    heard: list[tuple[str, object, bool]] = []

    def subscriber(job: str) -> Callable[[object], None]:
        def hear(change: object) -> None:
            on_main_loop = threading.current_thread() is threading.main_thread()
            heard.append((job, change, on_main_loop))

        return hear

    reports.subscribe(subscriber("draw"), subscriber("log"))
    finished = Finished("ses_1")

    reporting = threading.Thread(target=reports.report, args=(finished,))
    reporting.start()
    reporting.join()

    assert settle(lambda: len(heard) == 2)
    assert heard == [("draw", finished, True), ("log", finished, True)]
