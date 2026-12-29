"""Two people acting at the same time, in an order the test decides.

The test holds the first transaction open on its own connection while a thread, which has another
connection, tries the second action. Instead of sleeping and hoping, the test asks PostgreSQL
until it says that the second is waiting for the first.
"""

import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from queue import Queue

from django.db import connection, transaction

TIMEOUT_SECONDS = 10


@contextmanager
def second_waits_for_first[T](second: Callable[[], T]) -> Iterator[Future[T]]:
    """Run the first action in the ``with`` block; ``second`` starts when the block ends.

    The first transaction commits only after ``second`` is waiting for it. Read the result of
    ``second`` after the ``with``.
    """
    with ThreadPoolExecutor(max_workers=1) as pool:
        result: Future[T] = Future()
        with transaction.atomic():
            yield result
            backend: Queue[int] = Queue()
            running = pool.submit(_run_and_disconnect, second, backend)
            _wait_until_blocked(backend.get(timeout=TIMEOUT_SECONDS), running)
        try:
            result.set_result(running.result(timeout=TIMEOUT_SECONDS))
        except Exception as error:
            result.set_exception(error)


def _run_and_disconnect[T](action: Callable[[], T], backend: Queue[int]) -> T:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_backend_pid()")
            backend.put(cursor.fetchone()[0])
        return action()
    finally:
        connection.close()


def _wait_until_blocked[T](backend: int, running: Future[T]) -> None:
    deadline = time.monotonic() + TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))", [backend])
            if cursor.fetchone()[0]:
                return
        if running.done():
            raise AssertionError(f"The second action did not wait for the first: {running}")
        time.sleep(0.01)
    raise AssertionError("The second action neither finished nor waited for the first")
