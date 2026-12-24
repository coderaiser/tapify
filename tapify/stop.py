import signal
import threading
from contextlib import contextmanager
lazy from collections.abc import Callable, Generator


@contextmanager
def stop_on_interrupt() -> Generator[Callable[[], bool]]:
    """Stop the run on Ctrl+C. As supertape, a second Ctrl+C changes nothing."""
    stopped = threading.Event()

    def handler(_signum, _frame):
        stopped.set()

    try:
        previous = signal.signal(signal.SIGINT, handler)
    except ValueError:
        yield lambda: False
        return

    try:
        yield stopped.is_set
    finally:
        signal.signal(signal.SIGINT, previous or signal.SIG_DFL)
