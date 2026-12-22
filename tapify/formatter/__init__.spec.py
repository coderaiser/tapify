import io

from tapify import test
from tapify.formatter import create_formatter


def _mod():
    class M:
        def start(self, event):
            return f'total={event.total}'

    return M()


@test('formatter: builtin name resolves')
def _(t):
    harness, facade = create_formatter('tap')
    expected = (True, True)
    t.deep_equal((hasattr(harness, 'write'), hasattr(facade, 'emit')), expected)
    t.end()


@test('formatter: module object accepted')
def _(t):
    buf = io.StringIO()
    harness, facade = create_formatter(_mod())
    harness.pipe(buf)
    facade.emit('start', {'total': 5})
    result = buf.getvalue()
    expected = 'total=5'
    t.equal(result, expected)
    t.end()


@test('formatter: unknown name raises ValueError')
def _(t):
    raised = False
    try:
        create_formatter('__nope__')
    except ValueError:
        raised = True
    t.ok(raised)
    t.end()


@test('formatter: emit with kwargs only')
def _(t):
    buf = io.StringIO()
    from tapify.formatters import tap as formatter_tap

    harness, facade = create_formatter(formatter_tap)
    harness.pipe(buf)
    facade.emit('success', count=1, message='hi')
    result = buf.getvalue()
    expected = 'ok 1 hi\n'
    t.equal(result, expected)
    t.end()


@test('formatter: entry-point lookup resolves custom name')
def _(t):
    import importlib.metadata

    from tapify.formatter import create_formatter as cf

    class FakeEP:
        name = 'custom-fmt'

        def load(self):
            return _mod()

    orig = importlib.metadata.entry_points
    setattr(importlib.metadata, 'entry_points', lambda group=None: [FakeEP()])  # noqa: B010
    try:
        harness, _facade = cf('custom-fmt')
    finally:
        setattr(importlib.metadata, 'entry_points', orig)  # noqa: B010
    t.ok(hasattr(harness, 'write'))
    t.end()
