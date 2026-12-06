from collections.abc import Callable
from concurrent.futures import Future


def call_on_loop[T](
    work: Callable[[], T],
    deliver: Callable[[Callable[[], None]], None],
    is_owner: Callable[[], bool],
) -> T:
    if is_owner():
        return work()
    result: Future[T] = Future()

    def complete() -> None:
        try:
            result.set_result(work())
        except Exception as error:
            result.set_exception(error)

    deliver(complete)
    return result.result()
