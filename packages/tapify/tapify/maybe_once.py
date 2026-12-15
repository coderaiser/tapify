import threading
from typing import Any


class _MaybeOnce:
    """Call the wrapped function one time. Later calls do nothing.

    Call disable_once() to run the function at each call.
    Call enable_once() to restore the default.
    Each instance has its own flag.
    """

    def __init__(self, fn):
        self._fn = fn
        self._called = False
        self._disabled = False
        self._lock = threading.Lock()

    def enable_once(self) -> None:
        self._disabled = False

    def disable_once(self) -> None:
        self._disabled = True

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        if self._disabled:
            return self._fn(*args, **kwargs)
        with self._lock:
            if self._called:
                return None
            self._called = True
        return self._fn(*args, **kwargs)


def maybe_once(fn) -> _MaybeOnce:
    """Wrap a function in a `_MaybeOnce` instance."""
    return _MaybeOnce(fn)
