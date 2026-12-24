import asyncio
import io
import os
import pathlib
import subprocess
import sys
import tempfile

from tapify import supertape, test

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


@test('parity: validation: the stack is only the test case', timeout=_SPAWN_MS)
def _(t):
    done = _cli('@test("scope: none")\ndef _(t): t.end()\n', '--no-worker')
    stack = done.stdout.split('stack: |-')[1].split('...')[0]
    result = len(stack.strip().splitlines())
    t.equal(result, 1)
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
