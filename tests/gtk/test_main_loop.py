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


def test_a_change_delivered_on_the_main_loop_reaches_each_subscriber_at_once() -> None:
    """The window's own decisions, made on the main loop, need no hop."""
    reports = MainLoopReports()
    heard: list[tuple[str, object]] = []
    reports.subscribe(
        lambda change: heard.append(("draw", change)),
        lambda change: heard.append(("log", change)),
    )
    finished = Finished("ses_1")

    reports.deliver(finished)

    assert heard == [("draw", finished), ("log", finished)]


def test_a_worker_waits_for_a_history_state_change_on_the_main_loop() -> None:
    from thoth.ui.main_loop import call_on_main_loop

    results: list[object] = []

    def on_main() -> bool:
        return threading.current_thread() is threading.main_thread()

    def fail() -> None:
        raise ValueError("failed")

    def work() -> None:
        results.append(call_on_main_loop(on_main))
        try:
            call_on_main_loop(fail)
        except ValueError as error:
            results.append(str(error))

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    assert settle(lambda: len(results) == 2)
    thread.join(timeout=1)
    assert results == [True, "failed"]
    assert call_on_main_loop(on_main)


def test_a_report_from_a_subscriber_follows_the_report_that_caused_it() -> None:
    from thoth.conversations import AdminClosed

    reports = MainLoopReports()
    heard = []
    ended = Finished("ses_1")
    closed = AdminClosed("ses_1", False)

    def derive(change) -> None:
        if change == ended:
            reports.deliver(closed)

    reports.subscribe(derive, heard.append)
    reports.deliver(ended)
    assert heard == [ended, closed]
