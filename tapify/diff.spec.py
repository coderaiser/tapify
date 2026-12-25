from tapify import test
from tapify.diff import diff


@test('diff: equal values return empty string')
def _(t):
    t.not_ok(diff(1, 1))
    t.end()


@test('diff: unequal values return diff block')
def _(t):
    result = diff(1, 2)
    t.match(result, r'diff: \|-')
    t.end()


@test('diff: minus line contains expected value')
def _(t):
    result = diff('hello', 'world')
    t.match(result, r'-.*hello')
    t.end()


@test('diff: plus line contains actual value')
def _(t):
    result = diff('hello', 'world')
    t.match(result, r'\+.*world')
    t.end()


@test('diff: colorize adds ansi codes on tty')
def _(t):
    import io
    import sys

    from tapify.diff import _colorize

    fake = io.StringIO()
    fake.isatty = lambda: True
    orig = sys.stdout
    sys.stdout = fake
    try:
        result = (_colorize('- x'), _colorize('+ y'), _colorize('  z'))
    finally:
        sys.stdout = orig
    expected = ('\x1b[32m- x\x1b[39m', '\x1b[31m+ y\x1b[39m', '  z')
    t.deep_equal(result, expected)
    t.end()


@test('diff: colorize keeps the line when stdout is not a tty')
def _(t):
    import io
    import sys

    from tapify.diff import _colorize

    fake = io.StringIO()
    fake.isatty = lambda: False
    orig = sys.stdout
    sys.stdout = fake
    try:
        result = _colorize('- x')
    finally:
        sys.stdout = orig
    expected = '- x'
    t.equal(result, expected)
    t.end()


@test('diff: pad_marker adds space after -/+ and to context')
def _(t):
    from tapify.diff import _pad_marker

    expected = ('- 1', '+ 2', '  3', '--- x')

    t.deep_equal(
        (_pad_marker('-1'), _pad_marker('+2'), _pad_marker(' 3'), _pad_marker('--- x')), expected
    )
    t.end()


@test('diff: header-only chunks return empty string')
def _(t):
    import tapify.diff as d

    orig = d.difflib.unified_diff
    setattr(d.difflib, 'unified_diff', lambda *a, **kw: iter(['--- ', '+++ ', '@@ -1 +1 @@']))  # noqa: B010
    try:
        t.not_ok(d.diff(1, 2))
    finally:
        setattr(d.difflib, 'unified_diff', orig)  # noqa: B010
    t.end()


@test('diff: an equal line has the indent of a marked line')
def _(t):
    result = diff([1, 2], [1, 3])
    t.match(result, r'\n {8}\[\n')
    t.end()
