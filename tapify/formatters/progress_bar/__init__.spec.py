import io
import os
import re
import sys
from typing import override
from unittest import mock
lazy from collections.abc import Callable

from tapify import test
from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    TestEndEvent,
    TestEvent,
)
from tapify.formatters import progress_bar as fpb
from tapify.supertape import create_test


def _with_env[Result](env: dict[str, str | None], fn: Callable[[], Result]) -> Result:
    saved = {k: os.environ.get(k) for k in env}
    for k, v in env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = str(v)
    try:
        return fn()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _run(fn_map, env=None) -> str:
    def _inner():
        buf = io.StringIO()
        t_fn, _, run = create_test(formatter=fpb, stream=buf)
        for msg, fn in fn_map.items():
            t_fn(msg)(fn)
        run()
        return buf.getvalue()[1:]

    return _with_env(env or {'CI': '1'}, _inner)


@test('formatter_progress_bar: CI mode shows TAP header')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    result = _run({'scope: x': fn}, env={'CI': '1'})
    t.match(result, r'TAP version 13')
    t.end()


@test('formatter_progress_bar: failure shows test name')
def _(t):
    def fn(t2):
        t2.ok(False)
        t2.end()

    result = _run({'scope: failing': fn}, env={'CI': '1'})
    t.match(result, r'# scope: failing')
    t.end()


@test('formatter_progress_bar: failure line uses emoji prefix')
def _(t):
    def fn(t2):
        t2.ok(False)
        t2.end()

    result = _run({'scope: x': fn}, env={'CI': '1'})
    t.match(result, r'❌ not ok 1')
    t.end()


@test('formatter_progress_bar: passing tests print no per-test line')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    result = _run({'scope: x': fn}, env={'CI': '1'})
    t.not_match(result, r'^ok 1')
    t.end()


@test('formatter_progress_bar: all-pass end shows ok emoji')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    result = _run({'scope: x': fn}, env={'CI': '1'})
    t.match(result, r'✅')
    t.end()


@test('formatter_progress_bar: skip shows warning emoji')
def _(t):
    def _inner():
        buf = io.StringIO()
        t_fn, _, run = create_test(formatter=fpb, stream=buf)

        @t_fn.skip('scope: skipped')
        def fn(t2):
            t2.ok(True)
            t2.end()

        run()
        return buf.getvalue()[1:]

    result = _with_env({'CI': '1'}, _inner)
    t.match(result, r'⚠️')
    t.end()


@test('formatter_progress_bar: no-stack omits stack trace')
def _(t):
    def fn(t2):
        t2.ok(False)
        t2.end()

    result = _run({'scope: x': fn}, env={'CI': '1', 'TAPIFY_PROGRESS_BAR_STACK': '0'})
    t.not_match(result, r'stack: \|-')
    t.end()


@test('formatter_progress_bar: _get_stream returns devnull when CI=1')
def _(t):
    def _inner():
        stream = fpb._get_stream(total=200)
        t.not_equal(stream, sys.stderr)

    _with_env({'CI': '1', 'TAPIFY_PROGRESS_BAR': None}, _inner)
    t.end()


@test('formatter_progress_bar: _get_stream returns stderr when forced on')
def _(t):
    def _inner():
        stream = fpb._get_stream(total=1)
        t.equal(stream, sys.stderr)

    _with_env({'TAPIFY_PROGRESS_BAR': '1', 'COLUMNS': '200'}, _inner)
    t.end()


class _DelegatingStream:
    """Act like the colorama wrapper of a Windows console.

    The wrapper defines write(). It forwards flush() and isatty() with __getattr__.
    """

    def __init__(self, stream):
        self._stream = stream

    def write(self, text):
        return self._stream.write(text)

    def __getattr__(self, name):
        return getattr(self._stream, name)


@test('formatter_progress_bar: _get_stream accepts a stderr that forwards its methods')
def _(t):
    wrapped = _DelegatingStream(io.StringIO())
    saved = sys.stderr
    sys.stderr = wrapped

    def _inner():
        return fpb._get_stream(total=1)

    try:
        stream = _with_env({'TAPIFY_PROGRESS_BAR': '1', 'COLUMNS': '200'}, _inner)
    finally:
        sys.stderr = saved

    t.equal(stream, wrapped)
    t.end()


@test('formatter_progress_bar: _get_stream force off wins')
def _(t):
    def _inner():
        stream = fpb._get_stream(total=500)
        t.not_equal(stream, sys.stderr)

    _with_env({'TAPIFY_PROGRESS_BAR': '0', 'CI': None}, _inner)
    t.end()


@test('formatter_progress_bar: jetbrains adds a space')
def _(t):
    def _inner():
        result = fpb._format_ok()
        expected = '# ✅  ok'
        t.equal(result, expected)

    _with_env({'TERMINAL_EMULATOR': 'JetBrains-JediTerm'}, _inner)
    t.end()


@test('formatter_progress_bar: create_formatter protocol works')
def _(t):
    formatter = fpb.create_formatter('#ff0000')
    formatter.start(StartEvent(total=1))
    out = formatter.end(EndEvent(count=1, passed=1, failed=0, skipped=0))
    t.ok(out.startswith('\r') and 'TAP version 13' in out)
    t.end()


@test('formatter_progress_bar: non-CI bar renders and buffers')
def _(t):
    saved = {k: os.environ.get(k) for k in ('CI', 'TAPIFY_PROGRESS_BAR')}
    os.environ.pop('CI', None)
    os.environ['TAPIFY_PROGRESS_BAR'] = '1'
    captured = io.StringIO()
    orig_stderr = sys.stderr
    sys.stderr = captured
    try:
        fmt = fpb.create_formatter('#f9d472')
        fmt.start(StartEvent(total=1))
        fmt.test(TestEvent(test='scope: bar'))

        def bad(t2):
            t2.ok(False)
            t2.end()

        fmt.fail(
            FailEvent(
                at='at file.py:1',
                count=1,
                message='bad thing',
                operator='ok',
                result=False,
                expected=True,
                output='',
                error_stack='stack here',
            )
        )
        fmt.test_end(TestEndEvent(count=1, total=1))
        out = fmt.end(EndEvent(count=1, passed=0, failed=1, skipped=1))
        ok = all(
            re.search(p, out) for p in (r'# scope: bar', r'bad thing', r'⚠️ skip 1', r'# ❌ fail 1')
        )
        t.ok(ok and captured.getvalue().startswith('\r') and '█' in captured.getvalue())
    finally:
        sys.stderr = orig_stderr
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    t.end()


@test('formatter_progress_bar: color functions')
def _(t):
    class _NoTty(io.StringIO):
        @override
        def isatty(self):
            return False

    orig = sys.stderr
    sys.stderr = _NoTty()
    try:
        identity = fpb._color_fn('#ff0000')
        named = fpb._color_fn('red')
        unknown = fpb._color_fn('chartreuse')
    finally:
        sys.stderr = orig
    results = (identity('x'), named('x'), unknown('x'), fpb._devnull().__class__.__name__)
    expected = ('x', 'x', 'x', '_Devnull')
    t.deep_equal(results, expected)
    t.end()


@test('formatter_progress_bar: color functions emit ansi on a tty')
def _(t):
    class _Tty(io.StringIO):
        @override
        def isatty(self):
            return True

    orig = sys.stderr
    sys.stderr = _Tty()
    try:
        named = fpb._color_fn('red')
    finally:
        sys.stderr = orig
    result = named('x')
    expected = '\x1b[31mx\x1b[39m'
    t.equal(result, expected)
    t.end()


@test('formatter_progress_bar: comment is buffered')
def _(t):
    fmt = fpb.create_formatter()
    fmt.start(StartEvent(total=1))
    result = fmt.comment(CommentEvent(message='note'))
    out = fmt.end(EndEvent(count=1, passed=1, failed=0, skipped=0))
    t.ok(result is None and '# note' in out)
    t.end()


@test('formatter_progress_bar: devnull swallows writes')
def _(t):
    t.not_ok(fpb._devnull().write('ignored'))
    t.end()


@test('formatter_progress_bar: devnull swallows flush and is never a tty')
def _(t):
    stream = fpb._devnull()
    expected = (None, False)
    t.deep_equal((stream.flush(), stream.isatty()), expected)
    t.end()


@test('formatter_progress_bar: end does not write to stderr directly')
def _(t):
    captured = io.StringIO()
    orig = sys.stderr
    sys.stderr = captured
    try:
        fmt = fpb.create_formatter('#f9d472')
        fmt.start(StartEvent(total=1))
        out = fmt.end(EndEvent(count=1, passed=1, failed=0, skipped=0))
    finally:
        sys.stderr = orig
    t.ok(out.startswith('\r') and captured.getvalue() == '')
    t.end()


@test('formatter_progress_bar: payload looks like supertape cliProgress format')
def _(t):
    rendered = fpb._render_bar(10, 4, '#f9d472', 'scope: x')
    t.match(rendered, r'40% | 👌 | 4/10 | scope: x')
    t.end()


@test('formatter_progress_bar: payload shows failed count after failure')
def _(t):
    class _NoTty(io.StringIO):
        @override
        def isatty(self):
            return False

    orig = sys.stderr
    sys.stderr = _NoTty()
    try:
        fmt = fpb.create_formatter()
        fmt.start(StartEvent(total=1))
        fmt.test(TestEvent(test='scope: bad'))
        fmt.fail(FailEvent(at='', count=1, message='m', operator='ok', result=False, expected=True))
        fmt.test_end(TestEndEvent(count=1, total=1))
    finally:
        sys.stderr = orig
    rendered = fmt.renders[0]
    t.match(rendered, r' \| 1 \| 1/1 \| scope: bad')
    t.end()


@test('formatter_progress_bar: no 👌 after failure')
def _(t):
    class _NoTty(io.StringIO):
        @override
        def isatty(self):
            return False

    orig = sys.stderr
    sys.stderr = _NoTty()
    try:
        fmt = fpb.create_formatter()
        fmt.start(StartEvent(total=1))
        fmt.test(TestEvent(test='scope: bad'))
        fmt.fail(FailEvent(at='', count=1, message='m', operator='ok', result=False, expected=True))
        fmt.test_end(TestEndEvent(count=1, total=1))
    finally:
        sys.stderr = orig
    rendered = fmt.renders[0]
    t.not_match(rendered, r'👌')
    t.end()


@test('formatter_progress_bar: failed count resets on next test')
def _(t):
    fmt = fpb.create_formatter()
    fmt.start(StartEvent(total=2))
    fmt.test(TestEvent(test='a'))
    fmt.fail(FailEvent(at='', count=1, message='m', operator='ok', result=False, expected=True))
    fmt.test_end(TestEndEvent(count=1, total=2))
    fmt.test(TestEvent(test='b'))
    fmt.test_end(TestEndEvent(count=2, total=2))
    first = fmt.renders[0]
    t.not_match(first, r'👌')
    t.end()


@test('formatter_progress_bar: 👌 returns on passing test')
def _(t):
    fmt = fpb.create_formatter()
    fmt.start(StartEvent(total=2))
    fmt.test(TestEvent(test='a'))
    fmt.fail(FailEvent(at='', count=1, message='m', operator='ok', result=False, expected=True))
    fmt.test_end(TestEndEvent(count=1, total=2))
    fmt.test(TestEvent(test='b'))
    fmt.test_end(TestEndEvent(count=2, total=2))
    second = fmt.renders[1]
    t.match(second, r'\| 👌 \|')
    t.end()


@test('formatter_progress_bar: red count is colored on a tty')
def _(t):
    class _Tty(io.StringIO):
        @override
        def isatty(self):
            return True

    orig = sys.stderr
    sys.stderr = _Tty()
    try:
        colored = fpb.bar_color_red(3)
    finally:
        sys.stderr = orig
    expected = '\x1b[31m3\x1b[39m'
    t.equal(colored, expected)
    t.end()


_ANSI_RE = re.compile(r'\x1b\[[0-9;]*m')


@test('formatter_progress_bar: _visible_len counts wide chars as 2 columns')
def _(t):
    result = fpb._visible_len('a👌b')
    t.equal(result, 4)
    t.end()


@test('formatter_progress_bar: rendered bar fits in one terminal line')
def _(t):
    import shutil

    columns = shutil.get_terminal_size().columns
    rendered = fpb._render_bar(10, 4, '#f9d472', 'scope: x')
    visible = fpb._visible_len(_ANSI_RE.sub('', rendered))
    t.ok(visible < columns)
    t.end()


@test('formatter_progress_bar: consecutive renders stay on one line')
def _(t):
    fmt = fpb.create_formatter()
    fmt.start(StartEvent(total=10))
    writes = []

    class _Stream:
        def write(self, s):
            writes.append(s)

        def isatty(self):
            return False

        def flush(self):
            return None

    import os as _os

    saved = _os.environ.get('TAPIFY_PROGRESS_BAR')
    _os.environ['TAPIFY_PROGRESS_BAR'] = '1'
    orig_stderr = sys.stderr
    sys.stderr = _Stream()
    try:
        for i in range(1, 11):
            fmt.test(TestEvent(test=f'scope: test number {i}'))
            fmt.test_end(TestEndEvent(count=i, total=10))
    finally:
        sys.stderr = orig_stderr
        if saved is None:
            _os.environ.pop('TAPIFY_PROGRESS_BAR', None)
        else:
            _os.environ['TAPIFY_PROGRESS_BAR'] = saved
    t.ok(all('\n' not in chunk for chunk in writes))
    t.end()


@test('formatter_progress_bar: end clears bar line before output')
def _(t):
    stderr_writes = []

    class _FakeTty(io.StringIO):
        @override
        def write(self, s):
            stderr_writes.append(s)

        @override
        def flush(self):
            return None

        @override
        def isatty(self):
            return True

    saved = os.environ.get('TAPIFY_PROGRESS_BAR')
    os.environ['TAPIFY_PROGRESS_BAR'] = '1'
    orig_stderr = sys.stderr
    sys.stderr = _FakeTty()
    try:
        fmt = fpb.create_formatter()
        fmt.start(StartEvent(total=1))
        fmt.test(TestEvent(test='scope: x'))
        fmt.test_end(TestEndEvent(count=1, total=1))
        out = fmt.end(EndEvent(count=1, passed=1, failed=0, skipped=0))
    finally:
        sys.stderr = orig_stderr
        if saved is None:
            os.environ.pop('TAPIFY_PROGRESS_BAR', None)
        else:
            os.environ['TAPIFY_PROGRESS_BAR'] = saved

    clear_writes = [w for w in stderr_writes if '\x1b[2K' in w]
    t.ok(len(clear_writes) > 0 and '\x1b' not in out)
    t.end()


@test('formatter_progress_bar: start hides cursor on tty bar stream')
def _(t):
    writes = []

    class _FakeTty(io.StringIO):
        @override
        def write(self, s):
            writes.append(s)

        @override
        def flush(self):
            return None

        @override
        def isatty(self):
            return True

    saved = os.environ.get('TAPIFY_PROGRESS_BAR')
    os.environ['TAPIFY_PROGRESS_BAR'] = '1'
    orig_stderr = sys.stderr
    sys.stderr = _FakeTty()
    try:
        fmt = fpb.create_formatter()
        fmt.start(StartEvent(total=5))
    finally:
        sys.stderr = orig_stderr
        if saved is None:
            os.environ.pop('TAPIFY_PROGRESS_BAR', None)
        else:
            os.environ['TAPIFY_PROGRESS_BAR'] = saved

    t.ok(any('\x1b[?25l' in w for w in writes))
    t.end()


@test('formatter_progress_bar: _truncate fits limit and marks cut')
def _(t):
    result = fpb._truncate('hello world', 5)
    expected = 'hell…'
    t.equal(result, expected)
    t.end()


@test('formatter_progress_bar: _truncate keeps short strings')
def _(t):
    result = fpb._truncate('hi', 5)
    expected = 'hi'
    t.equal(result, expected)
    t.end()


@test('formatter_progress_bar: _truncate of zero limit is empty')
def _(t):
    t.not_ok(fpb._truncate('anything', 0))
    t.end()


@test('formatter_progress_bar: _truncate respects wide char widths')
def _(t):
    result = fpb._truncate('a👌b', 3)
    expected = 'a…'
    t.equal(result, expected)
    t.end()


@test('formatter_progress_bar: long test name stays on one terminal line')
def _(t):
    import shutil

    columns = shutil.get_terminal_size().columns
    long_name = 'formatter_progress_bar: a very long failing test name ' * 2
    rendered = fpb._render_bar(100, 1, '#f9d472', long_name)
    visible = fpb._visible_len(_ANSI_RE.sub('', rendered))
    t.ok(visible <= columns - 1)
    t.end()


@test('formatter_progress_bar: two formatters keep their own total')
def _(t):
    def _inner():
        first = fpb.create_formatter()
        second = fpb.create_formatter()
        first.start(StartEvent(total=2))
        second.start(StartEvent(total=4))
        first.test(TestEvent(test='scope: a'))
        first.test_end(TestEndEvent(count=1, total=0))
        return first.renders

    rendered = _with_env({'TAPIFY_PROGRESS_BAR': '0'}, _inner)
    t.match(rendered[-1], r'1/2 \|')
    t.end()


class _Tty(io.StringIO):
    def isatty(self):
        return True


@test('formatter_progress_bar: a redraw erases the rest of the line in a tty')
def _(t):
    def _inner():
        stream = _Tty()
        orig = sys.stderr
        sys.stderr = stream
        try:
            fmt = fpb.ProgressBarFormatter()
            fmt.start(StartEvent(total=2))
            fmt.test(TestEvent(test='scope: long name'))
            fmt.test_end(TestEndEvent(count=1, total=2))
            return stream.getvalue()
        finally:
            sys.stderr = orig

    t.ok(
        _with_env({'TAPIFY_PROGRESS_BAR': '1', 'COLUMNS': '200'}, _inner).endswith(
            'scope: long name\x1b[K'
        )
    )
    t.end()


def _bar_size(count, done, name, columns='100'):
    def _inner():
        rendered = fpb._render_bar(count, done, '#f9d472', name)
        return len(_ANSI_RE.sub('', rendered).split(' ')[0])

    return _with_env({'COLUMNS': columns}, _inner)


@test('formatter_progress_bar: the bar has a fixed size')
def _(t):
    result = _bar_size(10, 4, 'scope: x')
    t.equal(result, 40)
    t.end()


@test('formatter_progress_bar: the bar keeps its size when the name changes')
def _(t):
    expected = _bar_size(10, 4, 'scope: x')
    result = _bar_size(10, 4, 'scope: ' + 'x' * 200)
    t.equal(result, expected)
    t.end()


@test('formatter_progress_bar: the bar keeps its size when the progress changes')
def _(t):
    expected = _bar_size(200, 1, 'scope: x')
    result = _bar_size(200, 199, 'scope: x')
    t.equal(result, expected)
    t.end()


@test('formatter_progress_bar: the bar gets smaller in a narrow terminal')
def _(t):
    result = _bar_size(10, 4, 'scope: x', '50')
    t.ok(result < 40)
    t.end()


@test('formatter_progress_bar: the line fits in a narrow terminal')
def _(t):
    def _inner():
        rendered = fpb._render_bar(10, 4, '#f9d472', 'scope: x')
        return fpb._visible_len(_ANSI_RE.sub('', rendered))

    result = _with_env({'COLUMNS': '30'}, _inner)
    t.ok(result < 30)
    t.end()


class _FakeTerminal(io.StringIO):
    """A stderr that is a terminal. Remembers each write and the file number it is asked for."""

    def __init__(self):
        super().__init__()
        self.writes = []

    @override
    def write(self, s):
        self.writes.append(s)
        return len(s)

    @override
    def isatty(self):
        return True

    @override
    def fileno(self):
        return 2


def _on_tty(fn):
    """Run fn with a terminal as stderr and the bar on. Return what was written."""
    err = _FakeTerminal()
    orig = sys.stderr
    sys.stderr = err
    try:
        _with_env({'TAPIFY_PROGRESS_BAR': '1'}, fn)
    finally:
        sys.stderr = orig
    return ''.join(err.writes)


@test('formatter_progress_bar: start turns the line wrap off, a long line cannot wrap')
def _(t):
    def run():
        fpb.create_formatter().start(StartEvent(total=5))

    t.ok('\x1b[?7l' in _on_tty(run))
    t.end()


@test('formatter_progress_bar: end turns the line wrap on again')
def _(t):
    def run():
        fmt = fpb.create_formatter()
        fmt.start(StartEvent(total=5))
        fmt.end(EndEvent(count=1, passed=1, failed=0, skipped=0))

    t.ok(_on_tty(run).endswith('\x1b[?7h\x1b[?25h'))
    t.end()


@test('formatter_progress_bar: columns come from the terminal that the bar is drawn on')
def _(t):
    def real_size(_fd):
        return os.terminal_size((50, 24))

    stream = _FakeTerminal()
    with mock.patch('os.get_terminal_size', real_size):
        result = _with_env({'COLUMNS': '200'}, lambda: fpb._columns(stream))
    t.equal(result, 50)
    t.end()


@test('formatter_progress_bar: columns fall back to COLUMNS when stream is not a terminal')
def _(t):
    result = _with_env({'COLUMNS': '77'}, lambda: fpb._columns(io.StringIO()))
    t.equal(result, 77)
    t.end()


@test('formatter_progress_bar: columns fall back when the terminal cannot tell its size')
def _(t):
    def broken(_fd):
        raise OSError

    stream = _FakeTerminal()
    with mock.patch('os.get_terminal_size', broken):
        result = _with_env({'COLUMNS': '66'}, lambda: fpb._columns(stream))
    t.equal(result, 66)
    t.end()


@test('formatter_progress_bar: a bar drawn on a terminal fits the width of that terminal')
def _(t):
    def real_size(_fd):
        return os.terminal_size((50, 24))

    def run():
        fmt = fpb.create_formatter()
        fmt.start(StartEvent(total=5))
        fmt.test(TestEvent(test='scope: ' + 'long ' * 30))
        fmt.test_end(TestEndEvent(count=1, total=5, failed=0, test='x'))

    with mock.patch('os.get_terminal_size', real_size):
        out = _with_env({'COLUMNS': '200'}, lambda: _on_tty(run))
    line = re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', out.split('\r')[-1])
    t.ok(fpb._visible_len(line) < 50)
    t.end()


def _render_fail(event: FailEvent) -> str:
    saved = os.environ.get('TAPIFY_PROGRESS_BAR')
    os.environ['TAPIFY_PROGRESS_BAR'] = '1'
    orig_stderr = sys.stderr
    sys.stderr = io.StringIO()
    try:
        fmt = fpb.create_formatter('#f9d472')
        fmt.start(StartEvent(total=1))
        fmt.fail(event)
        return fmt.end(EndEvent(count=1, passed=0, failed=1))
    finally:
        sys.stderr = orig_stderr
        if saved is None:
            os.environ.pop('TAPIFY_PROGRESS_BAR', None)
        else:
            os.environ['TAPIFY_PROGRESS_BAR'] = saved


@test('formatter_progress_bar: fail operator has no expected and no result lines')
def _(t):
    event = FailEvent(at='at a.py:1', count=1, message='Timed out after 3000ms', operator='fail')
    result = _render_fail(event)
    t.match(result, r'(?s)\A(?!.*(expected|result):).*operator: fail')
    t.end()


@test('formatter_progress_bar: equal operator prints None as expected and result')
def _(t):
    event = FailEvent(count=1, message='m', operator='equal', result=None, expected=None)
    result = _render_fail(event)
    t.match(result, r'expected: \|-\n      None\n    result: \|-\n      None')
    t.end()


def _frames(*moments):
    fmt = fpb.create_formatter('red')
    stream = _Tty()
    with (
        mock.patch('tapify.formatters.progress_bar._get_stream', return_value=stream),
        mock.patch('tapify.formatters.progress_bar.time', **{'monotonic.side_effect': moments}),
    ):
        for _moment in moments:
            fmt.test_end(TestEndEvent(total=1000, test='scope: frame'))
    return stream.getvalue()


@test('formatter_progress_bar: draws one frame in 100ms')
def _(t):
    result = _frames(1.0, 1.01, 1.05).count('\r')
    expected = 1
    t.equal(result, expected)
    t.end()


@test('formatter_progress_bar: draws the next frame after 100ms')
def _(t):
    result = _frames(1.0, 1.01, 1.2).count('\r')
    expected = 2
    t.equal(result, expected)
    t.end()
