import io
import json

from tapify import test
from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
)
from tapify.formatters import json_lines as formatter_json_lines
from tapify.supertape import create_test


def _run_and_parse(fn_map) -> list[dict[str, object]]:
    buf = io.StringIO()
    t_fn, _, run = create_test(formatter=formatter_json_lines, stream=buf)
    for msg, fn in fn_map.items():
        t_fn(msg)(fn)
    run()
    return [json.loads(line) for line in buf.getvalue().splitlines() if line.strip()]


@test('formatter_json_lines: test_end line has count total failed test')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    lines = _run_and_parse({'scope: x': fn})
    end_line = lines[-1]
    t.deep_equal(
        set(end_line.keys()) & {'count', 'passed', 'failed', 'skipped'},
        {'count', 'passed', 'failed', 'skipped'},
    )
    t.end()


@test('formatter_json_lines: skip produces end line with skipped count')
def _(t):
    buf = io.StringIO()
    t_fn, _, run = create_test(formatter=formatter_json_lines, stream=buf)

    @t_fn.skip('scope: skipped')
    def fn(t2):
        t2.ok(True)
        t2.end()

    run()
    lines = [json.loads(line) for line in buf.getvalue().splitlines() if line.strip()]
    result = lines[-1]['skipped']
    t.equal(result, 1)
    t.end()


@test('formatter_json_lines: comment produces no output')
def _(t):
    def fn(t2):
        t2.comment('hi')
        t2.ok(True)
        t2.end()

    lines = _run_and_parse({'scope: x': fn})
    result = len(lines)
    t.equal(result, 2)
    t.end()


@test('formatter_json_lines: fail line contains test name')
def _(t):
    def fn(t2):
        t2.ok(False)
        t2.end()

    lines = _run_and_parse({'scope: failing': fn})
    fail_lines = [line for line in lines if 'operator' in line]
    result = fail_lines[0]['test']
    expected = 'scope: failing'
    t.equal(result, expected)
    t.end()


@test('formatter_json_lines: start and success produce nothing')
def _(t):
    results = (
        formatter_json_lines.create_formatter().start(StartEvent(total=1)),
        formatter_json_lines.create_formatter().success(SuccessEvent(count=1, message='x')),
        formatter_json_lines.create_formatter().comment(CommentEvent(message='hi')),
    )
    expected = (None, None, None)
    t.deep_equal(results, expected)
    t.end()


@test('formatter_json_lines: test_end returns its line at once')
def _(t):
    event = TestEndEvent(count=1, total=2, failed=0, test='scope: one')
    result = formatter_json_lines.create_formatter().test_end(event)
    expected = '{"count": 1, "total": 2, "failed": 0, "test": "scope: one"}\n'
    t.equal(result, expected)
    t.end()


@test('formatter_json_lines: end returns only the summary when nothing failed')
def _(t):
    event = EndEvent(count=1, passed=1, failed=0, skipped=0)
    result = formatter_json_lines.create_formatter().end(event)
    expected = '{"count": 1, "passed": 1, "failed": 0, "skipped": 0}\n'
    t.equal(result, expected)
    t.end()


class _Writes(io.StringIO):
    """A stream that remembers each write apart."""

    def __init__(self):
        super().__init__()
        self.chunks = []

    def write(self, text):
        self.chunks.append(text)
        return len(text)


@test('formatter_json_lines: a line is written when its test ends, not at the end of the run')
def _(t):
    def one(t2):
        t2.ok(True)
        t2.end()

    stream = _Writes()
    t_fn, _, run = create_test(formatter=formatter_json_lines, stream=stream)
    t_fn('scope: one')(one)
    t_fn('scope: two')(one)
    run()
    lines = [json.loads(chunk) for chunk in stream.chunks]
    expected = ['scope: one', 'scope: two']
    t.deep_equal([line['test'] for line in lines[:2]], expected)
    t.end()


@test('formatter_json_lines: a failed assertion comes before the summary, after the test lines')
def _(t):
    def bad(t2):
        t2.ok(False)
        t2.end()

    lines = _run_and_parse({'scope: bad': bad})
    expected = [False, True, True]
    t.deep_equal(['operator' in line or 'passed' in line for line in lines], expected)
    t.end()
