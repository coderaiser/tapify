import threading


def maybe_once(fn):
    """Decorator. Wrapped fn runs once; subsequent calls are no-ops.

    When wrapper.disable_once() is active, the fn runs every time.
    Each wrapped fn owns its flag.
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
