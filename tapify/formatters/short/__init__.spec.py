import io
import re

from tapify import test
from tapify.formatter.event import FailEvent
from tapify.formatters import short as formatter_short
from tapify.supertape import create_test

NOT_OK_PATTERN = re.compile(r'not ok 1 should be truthy')
STACK_PATTERN = re.compile(r'stack: \|-')


def _run(fn_map) -> str:
    buf = io.StringIO()
    t_fn, _, run = create_test(formatter=formatter_short, stream=buf)
    for msg, fn in fn_map.items():
        t_fn(msg)(fn)
    run()
    return buf.getvalue()


@test('formatter_short: fail omits stack block')
def _(t):
    def bad(t2):
        t2.ok(False)
        t2.end()

    out = _run({'scope: bad': bad})
    t.ok(bool(NOT_OK_PATTERN.search(out)) and not STACK_PATTERN.search(out))
    t.end()


@test('formatter_short: passes look like tap')
def _(t):
    def good(t2):
        t2.ok(True)
        t2.end()

    out = _run({'scope: good': good})
    t.match(out, r'ok 1 should be truthy')
    t.end()


@test('formatter_short: custom output replaces yaml block')
def _(t):
    result = formatter_short.create_formatter().fail(
        FailEvent(
            at='at a.py:1',
            count=1,
            message='boom',
            operator='equal',
            result=1,
            expected=2,
            output='      diff: |-',
        )
    )
    expected = '\n'.join(
        [
            'not ok 1 boom',
            '  ---',
            '    operator: equal',
            '      diff: |-',
            '    at a.py:1',
            '  ...',
            '',
        ]
    )
    t.equal(result, expected + '\n')
    t.end()
