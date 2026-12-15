import threading


def maybe_once(fn):
    """Wrap a function. The wrapper runs the function one time. Later calls do nothing.

    Call wrapper.disable_once() to run the function at each call.
    Call wrapper.enable_once() to restore the default.
    Each wrapper has its own flag.
    """
    called = set()
    called_lock = threading.Lock()
    disabled = False

    def enable_once() -> None:
        nonlocal disabled
        disabled = False

    def disable_once() -> None:
        nonlocal disabled
        disabled = True

    def wrapper(*args, **kwargs):
        if disabled:
            return fn(*args, **kwargs)
        with called_lock:
            if fn in called:
                return None
            called.add(fn)
        return fn(*args, **kwargs)

    wrapper.enable_once = enable_once
    wrapper.disable_once = disable_once
    return wrapper
