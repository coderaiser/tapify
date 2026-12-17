"""Exercises the public surface declared in `__init__.pyi`.

Kept deliberately separate from the engine: this file is what `ty check --error all`
verifies in CI, so a change that breaks the public contract fails here, not somewhere
in the untyped internals. It also runs for real, so the stub can't drift from runtime
behavior unnoticed.
"""

from tapify import create_test, stub, test


@test('typed api: ok passes')
def _(t):
    t.comment('plain assertion')
    t.ok(True)
    t.end()


@test('typed api: equal compares values')
def _(t):
    t.equal(1 + 1, 2)
    t.end()


@test('typed api: not_equal compares values')
def _(t):
    t.not_equal(1, 2)
    t.end()


@test('typed api: deep_equal compares structures')
def _(t):
    expected = {'a': 1}
    t.deep_equal({'a': 1}, expected)
    t.end()


@test('typed api: not_deep_equal compares structures')
def _(t):
    t.not_deep_equal({'a': 1}, {'a': 2})
    t.end()


@test('typed api: match checks against a pattern')
def _(t):
    t.match('hello world', r'^hello')
    t.end()


@test('typed api: not_match checks against a pattern')
def _(t):
    t.not_match('hello world', r'^bye')
    t.end()


@test('typed api: fail reports an explicit failure, caught by an isolated run')
def _(t):
    t_fn, buf, run = create_test()

    @t_fn('scope: explicit fail')
    def _inner(t2):
        t2.fail('deliberate failure')
        t2.end()

    run()
    t.match(buf.getvalue(), r'not ok 1')
    t.end()


@test('typed api: only and skip keep the same t, on an isolated test function')
def _(t):
    t_fn, buf, run = create_test()

    @t_fn.skip('scope: skipped')
    def _skipped(t2):
        t2.ok(True)
        t2.end()

    @t_fn.only('scope: only')
    def _only(t2):
        t2.ok(True)
        t2.end()

    run()
    t.match(buf.getvalue(), r'ok 1')
    t.end()


_stub_calls: list[object] = []


def _record_and_run(ok, value):
    _stub_calls.append(value)
    ok(value)


@test('typed api: stub wraps a test function and proxies its operators')
@stub({'ok': _record_and_run})
def _(t):
    t.ok('x')
    t.end()


@test('typed api: stub proxy ran against the real t')
def _(t):
    expected = ['x']
    t.deep_equal(_stub_calls, expected)
    t.end()
