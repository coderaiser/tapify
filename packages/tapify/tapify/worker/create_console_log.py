import sys

SPLITTER = ">[tapify-splitter]<"
CONSOLE_LOG = "console:log"


def override_stdout(q):
    original = sys.stdout.write

    def _write(text: str) -> int:
        q.put((CONSOLE_LOG, {"message": text}))
        return len(text)

    setattr(sys.stdout, "write", _write)  # noqa: B010 - Assign write; sys.stdout has no write setter.
    return lambda: setattr(sys.stdout, "write", original)
