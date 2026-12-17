import signal
import threading
from collections.abc import Callable, Generator
from contextlib import contextmanager


@contextmanager
def stop_on_interrupt() -> Generator[Callable[[], bool]]:
    """Stop the run after the current test case on Ctrl+C. The second Ctrl+C interrupts."""
    stopped = threading.Event()

    def handler(_signum, _frame):
        stopped.set()
        signal.signal(signal.SIGINT, signal.default_int_handler)

    try:
        previous = signal.signal(signal.SIGINT, handler)
    except ValueError:
        # A signal handler can be set in the main thread only.
        yield lambda: False
        return

    try:
        yield stopped.is_set
    finally:
        signal.signal(signal.SIGINT, previous or signal.SIG_DFL)
