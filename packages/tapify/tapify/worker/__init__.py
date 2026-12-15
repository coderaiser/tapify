import asyncio
import queue
import sys
import threading

from tapify import config, exit_codes
from tapify.formatter import create_formatter
from tapify.run_tests import run_tests
from tapify.worker.create_console_log import override_stdout


class _QueueFormatter:
    def __init__(self, q: queue.Queue):
        self._q = q

    def emit(self, event: str, data: dict | None = None, **kwargs):
        self._q.put((event, data or kwargs))


def run_with_worker(tests, *, format_name, stream=None, is_stop=None) -> int:
    stream = stream or sys.stdout
    q: queue.Queue = queue.Queue()
    result_box = [None]
    worker_error: BaseException | None = None

    def _worker():
        nonlocal worker_error
        try:

            async def _run():
                result_box[0] = await run_tests(
                    tests, formatter=_QueueFormatter(q), is_stop=is_stop
                )

            asyncio.run(_run())
        except BaseException as e:  # noqa: BLE001 - Pass every error of the worker to the caller.
            worker_error = e
        finally:
            q.put(("__done__", {}))

    # Keep the raw write. override_stdout replaces it. The output of the formatter
    # must not go through the console-log redirection.
    thread = threading.Thread(target=_worker, daemon=True)
    raw_write = stream.write

    class _RawStream:
        # The harness uses this encoding to replace the characters that it cannot encode.
        encoding = getattr(stream, "encoding", None)

        @staticmethod
        def write(text):
            raw_write(text)

        @staticmethod
        def flush():
            pass

    harness, _ = create_formatter(format_name)
    harness.pipe(_RawStream())

    # Install the console-log redirection before the worker starts.
    # Then the redirection captures each print() call of a test case.
    restore = _override_stdout(q)
    thread.start()

    try:
        while True:
            event, data = q.get()
            if event == "__done__":
                break
            if event == "console:log":
                raw_write(data["message"])
                continue
            harness.write(event, data)
    finally:
        restore()

    thread.join()
    if worker_error is not None:
        raise worker_error
    return _exit_code(result_box[0] or {}, is_stop)


def run_without_worker(tests, *, format_name, stream=None, is_stop=None) -> int:
    stream = stream or sys.stdout

    async def _run():
        harness, formatter = create_formatter(format_name)
        harness.pipe(stream)
        return await run_tests(tests, formatter=formatter, is_stop=is_stop)

    result = asyncio.run(_run())
    return _exit_code(result, is_stop)


def _override_stdout(q):
    return override_stdout(q)


def _exit_code(result: dict, is_stop) -> int:
    if is_stop and is_stop():
        return exit_codes.WAS_STOP
    if result.get("failed"):
        return exit_codes.FAIL
    if config.check_skipped() and result.get("skipped"):
        return exit_codes.SKIPPED
    return exit_codes.OK
