import asyncio
import contextlib
import errno
import io
import os
import pathlib
import subprocess
import sys
import tempfile
from unittest import mock

from tapify import __main__ as main_module
from tapify import exit_codes, is_fail_tests, is_only_tests, is_skip_tests, supertape, test
from tapify.cli.parse_args import parse_args
from tapify.formatters.time import TimeFormatter
from tapify.operator_strip import strip_end_equal, strip_equal

_SPAWN_MS = 20_000
_HEAD = 'import asyncio, sys\nfrom tapify import test\n'


def _run_case(fn, *, extensions=None, test_format='tap') -> str:
    test_fn, stream, run = supertape.create_test(test_format=test_format)
    if extensions:
        test_fn = test_fn.extend(extensions)
    test_fn('scope: case', fn)
    run()
    assert isinstance(stream, io.StringIO)
    return stream.getvalue()


def _cli(body, *args, target=None, env=None, name='a.spec.py'):
    with tempfile.TemporaryDirectory() as root:
        path = pathlib.Path(root) / name
        path.write_text(_HEAD + body, encoding='utf-8')
        pattern = str(path) if target is None else target.replace('{root}', root)
        return subprocess.run(
            [sys.executable, '-m', 'tapify', pattern, '-f', 'tap', *args],
            env={**os.environ, **(env or {})},
            capture_output=True,
            check=False,
            text=True,
            encoding='utf-8',
        )


_PASSING = '@test("scope: pass")\ndef _(t): t.ok(True); t.end()\n'


def _returns(value):
    return lambda _operators: lambda: value


def _custom(t):
    t.custom()
    t.end()


@test('parity: extension: nothing returned is a failure')
def _(t):
    out = _run_case(_custom, extensions={'custom': _returns(None)})
    t.match(out, 'operator returns nothing, it will always fail')
    t.end()


@test('parity: extension: a returned function is a failure')
def _(t):
    out = _run_case(_custom, extensions={'custom': _returns(print)})
    t.match(out, 'returns nothing')
    t.end()


@test('parity: extension: a user function is named in the failure')
def _(t):
    out = _run_case(_custom, extensions={'custom': _returns(_custom)})
    t.match(out, "operator returns function, it will always fail: '_custom'")
    t.end()


def _async_is(operators):
    async def custom():
        await asyncio.sleep(0)
        return operators['ok'](True, 'async ok')

    return custom


@test('parity: extension: an async operator is awaited and reported')
def _(t):
    async def case(t2):
        await t2.custom()
        t2.end()

    out = _run_case(case, extensions={'custom': _async_is})
    t.match(out, 'ok 1 async ok')
    t.end()


@test('parity: extension: an async operator without await is a failure')
def _(t):
    out = _run_case(_custom, extensions={'custom': _async_is})
    t.match(out, "'async' operator called without 'await'")
    t.end()


@test('parity: extension: an async operator that resolves to nothing fails')
def _(t):
    async def case(t2):
        await t2.custom()
        t2.end()

    async def nothing():
        return None

    out = _run_case(case, extensions={'custom': lambda _operators: nothing})
    t.match(out, 'returns nothing')
    t.end()


def _exit_sync(t):
    sys.exit(0)


async def _exit_async(t):
    sys.exit(0)


@test('parity: sys.exit in a sync test case is a failure')
def _(t):
    out = _run_case(_exit_sync)
    t.match(out, 'not ok 1 SystemExit: 0')
    t.end()


@test('parity: sys.exit in an async test case is a failure')
def _(t):
    out = _run_case(_exit_async)
    t.match(out, 'not ok 1 SystemExit: 0')
    t.end()


def _boom(t):
    raise ValueError('boom')


@test('parity: exception: the message has the type')
def _(t):
    out = _run_case(_boom)
    t.match(out, 'not ok 1 ValueError: boom')
    t.end()


@test('parity: exception: at is the location of the test case')
def _(t):
    out = _run_case(_boom)
    t.not_match(out, 'at .*stack.py')
    t.end()


@test('parity: glob: an absolute pattern runs files', timeout=_SPAWN_MS)
def _(t):
    done = _cli(_PASSING, target='{root}/*.spec.py')
    t.match(done.stdout, '# pass 1')
    t.end()


@test('parity: validation: the stack is only the test case', timeout=_SPAWN_MS)
def _(t):
    done = _cli('@test("scope: none")\ndef _(t): t.end()\n', '--no-worker')
    stack = done.stdout.split('stack: |-')[1].split('...')[0]
    result = len(stack.strip().splitlines())
    t.equal(result, 1)
    t.end()


@test('parity: load: a syntax error exits UNHANDLED with a worker', timeout=_SPAWN_MS)
def _(t):
    done = _cli('def (\n')
    result = done.returncode
    t.equal(result, exit_codes.UNHANDLED)
    t.end()


@test('parity: load: a syntax error exits UNHANDLED without a worker', timeout=_SPAWN_MS)
def _(t):
    done = _cli('def (\n', '--no-worker')
    result = done.returncode
    t.equal(result, exit_codes.UNHANDLED)
    t.end()


@test('parity: load: a directory exits UNHANDLED', timeout=_SPAWN_MS)
def _(t):
    done = _cli(_PASSING, target='{root}')
    result = done.returncode
    t.equal(result, exit_codes.UNHANDLED)
    t.end()


@test('parity: closed pipe: no traceback', timeout=_SPAWN_MS)
def _(t):
    body = 'for i in range(3000):\n    test(f"scope: {i}", lambda t: (t.ok(True), t.end()))\n'
    results = []
    for flag in ('--worker', '--no-worker'):
        with tempfile.TemporaryDirectory() as root:
            path = pathlib.Path(root) / 'a.spec.py'
            path.write_text(_HEAD + body, encoding='utf-8')
            with subprocess.Popen(
                [sys.executable, '-m', 'tapify', str(path), '-f', 'tap', flag],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            ) as process:
                reader, errors = process.stdout, process.stderr
                assert reader and errors
                reader.readline()
                reader.close()
                error = errors.read()
            results.append((process.returncode, b'Traceback' in error or b'Broken' in error))
    t.deep_equal(results, [(exit_codes.FAIL, False)] * 2)
    t.end()


@test('parity: diff: only the changed item has a marker')
def _(t):
    with mock.patch('sys.stdout', io.StringIO()):
        out = _run_case(lambda t2: (t2.deep_equal({'a': [1, 2]}, {'a': [1, 3]}), t2.end()))
    marked = [line.strip() for line in out.splitlines() if line.strip()[:2] in ('- ', '+ ')]
    expected = ['-     3,', '+     2,']
    t.deep_equal(marked, expected)
    t.end()


@test('parity: cli: a format of an entry point is accepted')
def _(t):
    with mock.patch('importlib.metadata.entry_points') as entry_points:
        entry_points.return_value = [mock.Mock()]
        entry_points.return_value[0].name = 'mine'
        result = parse_args(['-f', 'mine']).format
    expected = 'mine'
    t.equal(result, expected)
    t.end()


@test('parity: cli: an unknown format exits INVALID_OPTION')
def _(t):
    with contextlib.redirect_stderr(io.StringIO()), mock.patch('sys.exit') as leave:
        parse_args(['-f', 'nope'])
    result = leave.call_args.args[0]
    t.equal(result, exit_codes.INVALID_OPTION)
    t.end()


class _Tty(io.StringIO):
    def isatty(self):
        return True


def _time_run(env, *, stream=None) -> tuple[str, str]:
    bar = stream or _Tty()
    with mock.patch.dict(os.environ, env), mock.patch('sys.stderr', bar):
        out = _run_case(lambda t2: (t2.ok(False), t2.end()), test_format='time')
    return out, bar.getvalue()


@test('parity: time: the bar has a clock')
def _(t):
    _, bar = _time_run({'TAPIFY_TIME': '1', 'TAPIFY_TIME_CLOCK': 'C'})
    t.match(bar, r'1/1 \| C 00:00 \| ')
    t.end()


@test('parity: time: TAPIFY_TIME_STACK=0 omits the stack')
def _(t):
    out, _ = _time_run({'TAPIFY_TIME': '0', 'TAPIFY_TIME_STACK': '0'})
    t.not_match(out, 'stack:')
    t.end()


@test('parity: time: no bar below TAPIFY_TIME_MIN')
def _(t):
    with mock.patch.dict(os.environ, {'TAPIFY_TIME_MIN': '5'}):
        os.environ.pop('TAPIFY_TIME', None)
        _, bar = _time_run({})
    t.not_ok(bar)
    t.end()


@test('parity: time: TAPIFY_TIME_COLOR colors the bar')
def _(t):
    _, bar = _time_run({'TAPIFY_TIME': '1', 'TAPIFY_TIME_COLOR': 'red'})
    t.match(bar, '\x1b\\[31m')
    t.end()


@test('parity: time: tick draws again when the clock changes')
def _(t):
    bar = _Tty()
    with (
        mock.patch.dict(os.environ, {'TAPIFY_TIME': '1'}),
        mock.patch('sys.stderr', bar),
        mock.patch('time.monotonic', side_effect=iter(range(0, 1000, 7)).__next__),
    ):
        formatter = TimeFormatter()
        formatter.start(mock.Mock(total=2))
        formatter.test(mock.Mock(test='scope: case'))
        formatter.test_end(mock.Mock(total=2, failed=0))
        before = bar.getvalue()
        formatter.tick()
    result = bar.getvalue()
    t.not_equal(result, before)
    t.end()


@test('parity: json-lines: TAPIFY_JSON_LINES_FAIL omits the test case lines')
def _(t):
    with mock.patch.dict(os.environ, {'TAPIFY_JSON_LINES_FAIL': '1'}):
        out = _run_case(lambda t2: (t2.ok(True), t2.end()), test_format='json-lines')
    result = len(out.splitlines())
    t.equal(result, 1)
    t.end()


def _flags():
    return is_only_tests(), is_skip_tests(), is_fail_tests()


@test('parity: run state: only, skip and fail are reported')
def _(t):
    test_fn, _, run = supertape.create_test()
    test_fn.only('scope: only', lambda t2: (t2.ok(False), t2.end()))
    test_fn('scope: other', _custom)
    run()
    result = _flags()
    expected = (True, True, True)
    t.deep_equal(result, expected)
    t.end()


@test('parity: run state: a clean run resets the flags')
def _(t):
    _run_case(lambda t2: (t2.ok(True), t2.end()))
    result = _flags()
    expected = (False, False, False)
    t.deep_equal(result, expected)
    t.end()


_STRIP = {'strip_equal': strip_equal, 'strip_end_equal': strip_end_equal}


@test('parity: strip_equal: removes colors, indents and empty lines')
def _(t):
    out = _run_case(
        lambda t2: (t2.strip_equal('  \x1b[31ma\x1b[39m\n\n b ', 'a\nb'), t2.end()),
        extensions=_STRIP,
    )
    t.match(out, '# ok')
    t.end()


@test('parity: strip_end_equal: keeps indents')
def _(t):
    out = _run_case(
        lambda t2: (t2.strip_end_equal('  a  \n\n', '  a'), t2.end()), extensions=_STRIP
    )
    t.match(out, '# ok')
    t.end()


class _Ready:
    def __await__(self):
        yield


@test('parity: extension: a custom awaitable without await is a failure')
def _(t):
    out = _run_case(_custom, extensions={'custom': _returns(_Ready())})
    t.match(out, "called without 'await'")
    t.end()


def _interrupt(t):
    raise KeyboardInterrupt


@test('parity: KeyboardInterrupt in a test case still stops the run')
def _(t):
    try:
        _run_case(_interrupt)
    except KeyboardInterrupt:
        t.pass_()
    t.end()


def _main(target, body) -> object:
    with tempfile.TemporaryDirectory() as root:
        (pathlib.Path(root) / 'a.spec.py').write_text(body, encoding='utf-8')
        argv = ['tapify', target.replace('{root}', root), '-f', 'tap', '--no-worker']
        with (
            mock.patch('sys.argv', argv),
            mock.patch('sys.stdout', io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            try:
                main_module.main()
            except SystemExit as error:
                return error.code
    return None


@test('parity: main: a load error exits UNHANDLED')
def _(t):
    result = _main('{root}/a.spec.py', 'def (\n')
    t.equal(result, exit_codes.UNHANDLED)
    t.end()


@test('parity: main: a directory is a load error')
def _(t):
    result = _main('{root}', '')
    t.equal(result, exit_codes.UNHANDLED)
    t.end()


@test('parity: main: a closed pipe exits FAIL and discards stdout')
def _(t):
    args = parse_args(['--no-worker'])
    with (
        mock.patch('tapify.worker.run_without_worker', side_effect=BrokenPipeError),
        mock.patch('os.dup2') as dup2,
        mock.patch('sys.stdout') as stdout,
    ):
        stdout.fileno.return_value = 1
        code = main_module._run(args)
    result = (code, dup2.call_count)
    expected = (exit_codes.FAIL, 1)
    t.deep_equal(result, expected)
    t.end()


def _run_with_error(error, os_name) -> tuple[int, int]:
    args = parse_args(['--no-worker'])
    with (
        mock.patch('tapify.worker.run_without_worker', side_effect=error),
        mock.patch('os.dup2') as dup2,
        mock.patch('sys.stdout') as stdout,
        mock.patch('sys.stderr'),
        mock.patch('os.name', os_name),
    ):
        stdout.fileno.return_value = 1
        code = main_module._run(args)
    return code, dup2.call_count


@test('parity: main: a closed pipe of Windows exits FAIL and discards stdout')
def _(t):
    result = _run_with_error(OSError(errno.EINVAL, 'Invalid argument'), 'nt')
    expected = (exit_codes.FAIL, 1)
    t.deep_equal(result, expected)
    t.end()


@test('parity: main: EINVAL is not a closed pipe outside of Windows')
def _(t):
    result = _run_with_error(OSError(errno.EINVAL, 'Invalid argument'), 'posix')
    expected = (exit_codes.UNHANDLED, 0)
    t.deep_equal(result, expected)
    t.end()
