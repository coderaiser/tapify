import io
import re

from tapify import test
from tapify.formatter.event import CommentEvent, FailEvent, TestEndEvent
from tapify.formatters import tap as formatter_tap
from tapify.formatters.tap import format_fail
from tapify.supertape import create_test

SKIP_PATTERN = re.compile(r'# skip 1')
FAIL_PATTERN = re.compile(r'# fail')


def _run(fn_map) -> str:
    """fn_map: {message: fn}. Returns full formatter output."""
    buf = io.StringIO()
    t_fn, _, run = create_test(formatter=formatter_tap, stream=buf)
    for msg, fn in fn_map.items():
        t_fn(msg)(fn)
    run()
    return buf.getvalue()


@test('formatter_tap: success line format')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    result = _run({'scope: x': fn})
    t.match(result, r'ok 1 should be truthy')
    t.end()


@test('formatter_tap: fail line format')
def _(t):
    def fn(t2):
        t2.ok(False)
        t2.end()

    result = _run({'scope: x': fn})
    t.match(result, r'not ok 1 should be truthy')
    t.end()


@test('formatter_tap: end section has plan line')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    result = _run({'scope: x': fn})
    t.match(result, r'1\.\.1')
    t.end()


@test('formatter_tap: end section has ok when all pass')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    result = _run({'scope: x': fn})
    t.match(result, r'# ok')
    t.end()


@test('formatter_tap: skip counted in end')
def _(t):
    buf = io.StringIO()
    t_fn, _, run = create_test(formatter=formatter_tap, stream=buf)

    @t_fn.skip('scope: skipped')
    def fn(t2):
        t2.ok(True)
        t2.end()

    run()
    out = buf.getvalue()
    t.ok(bool(SKIP_PATTERN.search(out)) and not FAIL_PATTERN.search(out))
    t.end()


@test('formatter_tap: comment hook writes comment line')
def _(t):
    result = formatter_tap.create_formatter().comment(CommentEvent(message='hello'))
    expected = '# hello\n'
    t.equal(result, expected)
    t.end()


@test('formatter_tap: test_end returns None')
def _(t):
    t.not_ok(formatter_tap.create_formatter().test_end(TestEndEvent(count=1)))
    t.end()


@test('formatter_tap: fail operator has no expected and no result lines')
def _(t):
    event = FailEvent(
        at='at a.py:1', count=1, message='Timed out after 3000ms', operator='fail', output=''
    )
    result = formatter_tap.format_fail(event)
    t.match(result, re.compile(r'(?s)\A(?!.*(expected|result):).*operator: fail'))
    t.end()


@test('formatter_tap: fail operator keeps the at line')
def _(t):
    event = FailEvent(at='at a.py:1', count=1, message='boom', operator='fail')
    result = formatter_tap.format_fail(event)
    t.match(result, r'    at a\.py:1')
    t.end()


@test('formatter_tap: equal operator prints null as expected and result')
def _(t):
    event = FailEvent(count=1, message='m', operator='equal', result='null', expected='null')
    result = formatter_tap.format_fail(event)
    t.match(result, r'expected: \|-\n      null\n    result: \|-\n      null')
    t.end()


@test('formatter_tap: a failure ends with one empty line')
def _(t):
    result = format_fail(FailEvent(count=1, message='x', operator='fail', output=''))
    expected = '  ...\n'
    t.equal(result[-len(expected) - 1 :], f'\n{expected}')
    t.end()
