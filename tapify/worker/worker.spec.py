import contextlib
import io
import os
import pathlib
import re
import sys
import tempfile
import threading
from functools import partial
from unittest import mock

from tapify import __main__ as main_module
from tapify import exit_codes, test
from tapify.cli.parse_args import parse_args
from tapify.test_case import TestCase
from tapify.worker import (
    _child,
    _exit_code,
    _portable,
    is_traced,
    run_with_worker,
    run_without_worker,
    serve,
)

_SPAWN_MS = 30_000
OK_PATTERN = re.compile(r'ok 1')


def _mk(fn):
    return TestCase(
        message=fn.__doc__ or 'scope: t', fn=fn, skip=False, only=False, extensions={}, timeout=3000
    )


def _pass(t):
    t.pass_()
    t.end()


def _fail(t):
    t.ok(False)
    t.end()


def _named(fn, name):
    d = _mk(fn)
    d.message = name
    return d


@test('worker: run_without_worker passes')
def _(t):
    buf = io.StringIO()
    code = run_without_worker([_named(_pass, 'scope: ok')], format_name='tap', stream=buf)
    t.ok(code == 0 and bool(OK_PATTERN.search(buf.getvalue())))
    t.end()


@test('worker: run_without_worker fails with FAIL code')
def _(t):
    buf = io.StringIO()
    code = run_without_worker([_named(_fail, 'scope: bad')], format_name='tap', stream=buf)
    t.equal(code, 1)
    t.end()


def _spec(body):
    directory = pathlib.Path(tempfile.mkdtemp())
    path = directory / 'case.spec.py'
    path.write_text(f'from tapify import test\n{body}\n', encoding='utf-8')
    return partial(main_module.load_tests, parse_args([str(path)]), [path])


def _case(message, line):
    return _spec(f'@test({message!r})\ndef _(t):\n    {line}\n    t.end()')


def _load_pass():
    return [_named(_pass, 'scope: ok')], _no_hooks


def _load_talk():
    return [_named(_talk, 'scope: talk')], _no_hooks


def _talk(t):
    print('hello-from-test')  # noqa: T201 - The test case checks the capture of print.
    t.equal({1}, {2})
    t.end()


def _no_hooks():
    return exit_codes.OK


def _load_broken():
    raise ValueError


def _load_system_exit():
    sys.exit(exit_codes.UNHANDLED)


def _load_interrupt():
    raise KeyboardInterrupt


class _Connection(list):
    def send(self, item):
        self.append(item)


def _served(load):
    connection = _Connection()
    serve(connection, threading.Event(), load)
    return connection


@test('worker: run_with_worker passes', timeout=_SPAWN_MS)
def _(t):
    buf = io.StringIO()
    code = run_with_worker(_case('scope: ok', 't.ok(True)'), format_name='tap', stream=buf)
    value = buf.getvalue()
    expected = (0, True, True)
    t.deep_equal((code, 'TAP version 13' in value, '# ok' in value), expected)
    t.end()


@test('worker: run_with_worker reports failures', timeout=_SPAWN_MS)
def _(t):
    buf = io.StringIO()
    code = run_with_worker(_case('scope: bad', 't.ok(False)'), format_name='tap', stream=buf)
    expected = (1, True)
    t.deep_equal((code, 'not ok 1' in buf.getvalue()), expected)
    t.end()


@test('worker: run_with_worker streams print and values of a failure', timeout=_SPAWN_MS)
def _(t):
    buf = io.StringIO()
    load = _case('scope: talk', "print('hello-from-test'); t.equal({1}, {2})")
    code = run_with_worker(load, format_name='json-lines', stream=buf)
    value = buf.getvalue()
    expected = (1, True, True)
    t.deep_equal((code, 'hello-from-test' in value, '"result": "\\"{1}\\""' in value), expected)
    t.end()


@test('worker: run_with_worker forwards a stop', timeout=_SPAWN_MS)
def _(t):
    load = _case('scope: ok', 't.ok(True)')
    code = run_with_worker(load, format_name='tap', stream=io.StringIO(), is_stop=lambda: True)
    t.equal(code, exit_codes.WAS_STOP)
    t.end()


@test('worker: run_with_worker exits UNHANDLED when the worker dies', timeout=_SPAWN_MS)
def _(t):
    with contextlib.redirect_stderr(io.StringIO()) as err:
        load = _spec('import os\nos._exit(7)')
        code = run_with_worker(load, format_name='tap', stream=io.StringIO())
    expected = (exit_codes.UNHANDLED, True)
    t.deep_equal((code, 'exited with code 7' in err.getvalue()), expected)
    t.end()


@test('worker: run_with_worker kills the worker on an error', timeout=_SPAWN_MS)
def _(t):
    def interrupt():
        raise KeyboardInterrupt

    load = _case('scope: ok', 't.ok(True)')
    try:
        run_with_worker(load, format_name='tap', stream=io.StringIO(), is_stop=interrupt)
    except KeyboardInterrupt:
        t.pass_()
    t.end()


@test('worker: run_with_worker writes the traceback of the worker', timeout=_SPAWN_MS)
def _(t):
    with contextlib.redirect_stderr(io.StringIO()) as err:
        load = _spec("raise RuntimeError('load boom')")
        code = run_with_worker(load, format_name='tap', stream=io.StringIO())
    expected = (exit_codes.UNHANDLED, True)
    t.deep_equal((code, 'load boom' in err.getvalue()), expected)
    t.end()


@test('worker: serve sends the events and the code')
def _(t):
    result = _served(_load_pass)[-1]
    expected = ('__done__', {'code': 0})
    t.deep_equal(result, expected)
    t.end()


@test('worker: serve keeps the code of a failure')
def _(t):
    result = _served(_load_talk)[-1]
    expected = ('__done__', {'code': 1})
    t.deep_equal(result, expected)
    t.end()


@test('worker: serve keeps the code of sys.exit')
def _(t):
    result = _served(_load_system_exit)[-1]
    expected = ('__done__', {'code': exit_codes.UNHANDLED})
    t.deep_equal(result, expected)
    t.end()


@test('worker: serve reports a second Ctrl+C')
def _(t):
    result = _served(_load_interrupt)[-1]
    expected = ('__done__', {'code': exit_codes.WAS_STOP})
    t.deep_equal(result, expected)
    t.end()


@test('worker: serve sends the error of a broken load')
def _(t):
    result = _served(_load_broken)[0][0]
    expected = '__error__'
    t.equal(result, expected)
    t.end()


@test('worker: a value that is not plain becomes a string')
def _(t):
    loop = []
    loop.append(loop)
    result = [_portable(value) for value in ([1, (2,)], {'a': 1}, {1}, loop)]
    expected = [[1, (2,)], {'a': 1}, '{1}', '[[...]]']
    t.deep_equal(result, expected)
    t.end()


@test('worker: is_traced sees a trace function')
def _(t):
    with mock.patch.object(sys, 'gettrace', return_value=print):
        result = is_traced()
    t.ok(result)
    t.end()


class _Cp1252Stream:
    """Windows console stand-in: raises UnicodeEncodeError on emoji."""

    encoding = 'cp1252'

    def __init__(self):
        self.written = []

    def write(self, text):
        text.encode(self.encoding)
        self.written.append(text)

    def flush(self):
        pass


@test('worker: run_with_worker survives unencodable output on cp1252 stream', timeout=_SPAWN_MS)
def _(t):
    stream = _Cp1252Stream()
    load = _case('scope: \U0001f44c', 't.ok(True)')
    code = run_with_worker(load, format_name='tap', stream=stream)
    expected = (0, True)
    t.deep_equal((code, 'ok 1' in ''.join(stream.written)), expected)
    t.end()


@test('worker: _exit_code stop beats fail')
def _(t):
    result = _exit_code({'failed': 3}, lambda: True)
    t.equal(result, 2)
    t.end()


@test('worker: _exit_code fail when no stop')
def _(t):
    result = _exit_code({'failed': 3}, None)
    t.equal(result, 1)
    t.end()


@test('worker: _exit_code skipped when check enabled')
def _(t):
    saved = os.environ.get('TAPIFY_CHECK_SKIPPED')
    os.environ['TAPIFY_CHECK_SKIPPED'] = '1'
    try:
        code = _exit_code({'failed': 0, 'skipped': 2}, None)
    finally:
        if saved is None:
            os.environ.pop('TAPIFY_CHECK_SKIPPED', None)
        else:
            os.environ['TAPIFY_CHECK_SKIPPED'] = saved
    t.equal(code, 5)
    t.end()


@test('worker: _exit_code ok otherwise')
def _(t):
    result = _exit_code({'failed': 0, 'skipped': 0}, None)
    t.equal(result, 0)
    t.end()


@test('worker: _child serves the run')
def _(t):
    connection = _Connection()
    saved = sys.stdin
    try:
        _child(_load_pass, connection, threading.Event())
    finally:
        sys.stdin = saved
    result = connection[-1]
    expected = ('__done__', {'code': 0})
    t.deep_equal(result, expected)
    t.end()
