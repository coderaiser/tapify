import asyncio
import multiprocessing
import os
import sys
import threading
import traceback
from contextlib import suppress

from tapify import config, exit_codes
from tapify.formatter import create_formatter
from tapify.run_tests import run_tests
from tapify.stop import stop_on_interrupt
from tapify.worker.create_console_log import CONSOLE_LOG, override_stdout

_DONE = '__done__'
_ERROR = '__error__'
_POLL_SECONDS = 0.05
_PLAIN = (type(None), bool, int, float, str)


class _QueueFormatter:
    def __init__(self, q):
        self._q = q

    def emit(self, event: str, data: dict | None = None, **kwargs):
        self._q.put((event, data or kwargs))


class _Channel:
    def __init__(self, connection):
        self._connection = connection
        self._lock = threading.Lock()

    def put(self, item):
        event, data = item
        portable = {key: _portable(value) for key, value in data.items()}
        with self._lock:
            self._connection.send((event, portable))


def _is_plain(value) -> bool:
    kind = type(value)
    if kind in _PLAIN:
        return True
    if kind in (list, tuple):
        return all(map(_is_plain, value))
    if kind is dict:
        return all(map(_is_plain, value)) and all(map(_is_plain, value.values()))
    return False


def _portable(value):
    with suppress(RecursionError):
        if _is_plain(value):
            return value
    return str(value)


def is_traced() -> bool:
    return bool(sys.gettrace() or sys.monitoring.get_tool(sys.monitoring.COVERAGE_ID))


def serve(connection, stopped, load):
    channel = _Channel(connection)
    restore = override_stdout(channel)
    code = failure = exit_codes.FAIL
    try:
        with stop_on_interrupt() as is_interrupted:

            def is_stop():
                return is_interrupted() or stopped.is_set()

            tests, end = load()
            failure = exit_codes.UNHANDLED
            formatter = _QueueFormatter(channel)
            result = asyncio.run(run_tests(tests, formatter=formatter, is_stop=is_stop))
            code = _exit_code(result, is_stop)
            if code == exit_codes.OK:
                code = end()
    except SystemExit as error:
        code = error.code
    except KeyboardInterrupt:
        code = exit_codes.WAS_STOP
    except BaseException:  # noqa: BLE001 - Pass every error of the worker to the caller.
        code = failure
        channel.put((_ERROR, {'message': traceback.format_exc()}))
    finally:
        restore()
        channel.put((_DONE, {'code': code}))


def _child(load, connection, stopped):
    with suppress(OSError):
        sys.stdin = open(0, closefd=False)  # noqa: SIM115
    serve(connection, stopped, load)


def run_with_worker(load, *, format_name, stream=None, is_stop=None) -> int:
    stream = stream or sys.stdout
    context = multiprocessing.get_context('spawn')
    receiver, sender = context.Pipe(duplex=False)
    stopped = context.Event()
    process = context.Process(target=_child, args=(load, sender, stopped))
    process.start()
    sender.close()

    try:
        code = _draw(receiver, stopped, format_name=format_name, stream=stream, is_stop=is_stop)
    except BaseException:
        process.kill()
        raise
    finally:
        receiver.close()
        process.join()

    if code is None:
        sys.stderr.write(f'tapify: worker exited with code {process.exitcode}{os.linesep}')
        return exit_codes.UNHANDLED
    return code


def _draw(receiver, stopped, *, format_name, stream, is_stop) -> int | None:
    raw_write = stream.write
    flush = getattr(stream, 'flush', lambda: None)

    class _RawStream:
        encoding = getattr(stream, 'encoding', None)

        @staticmethod
        def write(text):
            raw_write(text)

        @staticmethod
        def flush():
            flush()

    harness, _ = create_formatter(format_name)
    harness.pipe(_RawStream())

    while True:
        if is_stop and is_stop():
            stopped.set()
        harness.tick()
        if not receiver.poll(_POLL_SECONDS):
            continue
        try:
            event, data = receiver.recv()
        except EOFError:
            return None
        if event == _DONE:
            return data['code']
        if event == _ERROR:
            sys.stderr.write(data['message'])
        elif event == CONSOLE_LOG:
            raw_write(data['message'])
            flush()
        else:
            harness.write(event, data)


def run_without_worker(tests, *, format_name, stream=None, is_stop=None) -> int:
    stream = stream or sys.stdout

    async def _run():
        harness, formatter = create_formatter(format_name)
        harness.pipe(stream)
        return await run_tests(tests, formatter=formatter, is_stop=is_stop)

    result = asyncio.run(_run())
    return _exit_code(result, is_stop)


def _exit_code(result: dict, is_stop) -> int:
    if is_stop and is_stop():
        return exit_codes.WAS_STOP
    if result.get('failed'):
        return exit_codes.FAIL
    if config.check_skipped() and result.get('skipped'):
        return exit_codes.SKIPPED
    return exit_codes.OK
