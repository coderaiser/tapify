import traceback

_INTERNAL_DIRS = (
    "threading.py",
    "concurrent/",
    "asyncio/",
    "multiprocessing/",
    "queue.py",
    "runpy.py",
    "importlib/",
)


def is_internal(filename: str) -> bool:
    filename = filename.replace("\\", "/")
    return any(part in filename for part in _INTERNAL_DIRS)


def _is_user(filename: str) -> bool:
    filename = filename.replace("\\", "/")
    if filename.startswith("<"):
        return False
    if "site-packages" in filename:
        return False
    if "/tapify/tapify/" in filename and not filename.endswith(".spec.py"):
        return False
    if "/packages/formatter-" in filename and filename.endswith("__init__.py"):
        return False
    return not is_internal(filename)


def filter_frames(frames: list) -> list:
    """Return the frames of the user code in stack order. Drop the Python internal frames.

    Return all frames when no frame belongs to the user code.
    """
    kept = [frame for frame in frames if _is_user(frame.filename)]
    return kept or list(frames)


def get_stack() -> str:
    """Return the call stack as text. Start at the user code. Omit the Python internal frames."""
    return "".join(traceback.format_list(filter_frames(traceback.extract_stack())))


def get_at() -> str:
    """Return "at filename:lineno" of the deepest frame of the user code.

    Skip the runner frames and the Python internal frames.
    """
    all_frames = list(traceback.extract_stack())
    frames = all_frames
    if frames and not _is_user(frames[-1].filename):
        frames = frames[:-1]
    kept = [frame for frame in frames if _is_user(frame.filename)]
    if kept:
        frame = kept[-1]
        return f"at {frame.filename}:{frame.lineno}"
    last = all_frames[-1]
    return f"at {last.filename}:{last.lineno}"
