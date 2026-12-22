import io
from typing import TYPE_CHECKING

from tapify import supertape, test
from tapify.supertape import (
    Options,
    SupertapeState,
    _default_options,
    create_stream,
    create_test,
    init,
    stub,
)

if TYPE_CHECKING:
    from tapify.test_case import TestCase


@test('supertape: init stores options')
def _(t):
    init({'format': 'fail'})
    result = supertape.get_options()['format']
    init({'format': 'tap'})
    expected = 'fail'
    t.equal(result, expected)
    t.end()


@test('supertape: create_test isolates tests')
def _(t):
    t_fn, _buf, run = create_test(test_format='tap', stream=io.StringIO())
    expected = (True, True)
    t.deep_equal((callable(t_fn), callable(run)), expected)
    t.end()


@test('supertape: create_test runs and reports')
def _(t):
    buf = io.StringIO()
    t_fn, _, run = create_test(test_format='tap', stream=buf)

    @t_fn('scope: passing')
    def fn(t2):
        t2.ok(True)
        t2.end()

    run()
    t.match(buf.getvalue(), r'ok 1')
    t.end()


@test('supertape: skip decorator marks skipped')
def _(t):
    buf = io.StringIO()
    t_fn, _, run = create_test(test_format='tap', stream=buf)

    @t_fn.skip('scope: skipped')
    def fn(t2):
        t2.ok(True)
        t2.end()

    run()
    t.match(buf.getvalue(), r'# skip 1')
    t.end()


@test('supertape: only decorator filters')
def _(t):
    buf = io.StringIO()
    t_fn, _, run = create_test(test_format='tap', stream=buf)

    @t_fn('scope: one')
    def a(t2):
        t2.ok(True)
        t2.end()

    @t_fn.only('scope: two')
    def b(t2):
        t2.ok(True)
        t2.end()

    run()
    out = buf.getvalue()
    t.match(out, r'# skip 1')
    t.end()


@test('supertape: extend adds operators')
def _(t):
    buf = io.StringIO()
    t_fn, _, run = create_test(test_format='tap', stream=buf)
    is_even = t_fn.extend(
        {
            'even': lambda ops: lambda x: ops['ok'](x % 2 == 0),
        }
    )

    @is_even('math: even number')
    def fn(t2):
        t2.even(4)
        t2.end()

    run()
    t.match(buf.getvalue(), r'ok 1')
    t.end()


@test('supertape: stub proxies operators')
def _(t):
    calls = []

    @stub({'ok': lambda ok, value: calls.append(value)})
    def fn(t):
        t.ok('x')
        return t

    fake_t = type('T', (), {'ok': staticmethod(lambda v: None)})()
    result = fn(fake_t)
    stub_overrides = getattr(fn, '__tapify_stub__')  # noqa: B009 - fn is typed as the wrapped fn.
    expected = (['x'], True, '<lambda>')
    t.deep_equal((calls, result is not None, stub_overrides['ok'].__name__), expected)
    t.end()


@test('supertape: stub returns wrapped function result')
def _(t):
    @stub({'ok': lambda ok, value: None})
    def fn(t):
        t.ok('x')
        return 'done'

    fake_t = type('T', (), {'ok': staticmethod(lambda v: None)})()
    result = fn(fake_t)
    expected = 'done'
    t.equal(result, expected)
    t.end()


@test('supertape: create_stream returns harness for current format')
def _(t):
    init({'format': 'tap'})
    harness = create_stream()
    t.ok(hasattr(harness, 'write'))
    t.end()


@test('supertape: test.skip/only register globally')
def _(t):
    from tapify import supertape

    def fn(t2):
        t2.ok(True)
        t2.end()

    supertape.test.skip('scope: skipped-global')(fn)
    supertape.test.only('scope: only-global')(fn)
    messages = [entry.message for entry in supertape.get_tests()]
    only_entry = next(e for e in supertape.get_tests() if e.message == 'scope: only-global')
    supertape.reset()
    expected = (True, True)
    t.deep_equal(('scope: skipped-global' in messages, only_entry.only), expected)
    t.end()


@test('supertape: reset clears registered tests')
def _(t):
    from tapify import supertape

    def fn(t2):
        t2.ok(True)
        t2.end()

    supertape.test.skip('scope: skipped-global')(fn)
    supertape.reset()
    result = supertape.get_tests()
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('supertape: run executes registered tests into stream')
def _(t):
    from tapify import supertape

    buf = io.StringIO()
    supertape.reset()
    supertape.init({'format': 'tap', 'stream': buf})

    @test('scope: global-pass')
    def fn(t2):
        t2.ok(True)
        t2.end()

    result = supertape.run()
    supertape.reset()
    expected = (0, True)
    t.deep_equal((result['failed'], 'ok 1' in buf.getvalue()), expected)
    t.end()


@test('supertape: nested extend chains')
def _(t):
    buf = io.StringIO()
    t_fn, _, run = create_test(test_format='tap', stream=buf)
    base = t_fn.extend({'pos': lambda ops: lambda x: ops['ok'](x > 0)})
    nested = base.extend({'small': lambda ops: lambda x: ops['ok'](x < 10)})

    @nested('math: pos small')
    def fn(t2):
        t2.pos(5)
        t2.small(5)
        t2.end()

    run()
    t.match(buf.getvalue(), r'ok 1')
    t.end()


@test('supertape: two states do not share registered tests')
def _(t):
    first, second = SupertapeState(), SupertapeState()

    def fn(t2):
        t2.ok(True)
        t2.end()

    supertape.test('scope: first', fn, state=first)
    expected = (['scope: first'], [])
    t.deep_equal(([case.message for case in first.tests], second.tests), expected)
    t.end()


@test('supertape: two states do not share options')
def _(t):
    first, second = SupertapeState(), SupertapeState()
    init({'format': 'fail'}, state=first)
    result = (
        supertape.get_options(state=first)['format'],
        supertape.get_options(state=second)['format'],
    )
    expected = ('fail', 'tap')
    t.deep_equal(result, expected)
    t.end()


@test('supertape: reset of one state keeps the other state')
def _(t):
    first, second = SupertapeState(), SupertapeState()

    def fn(t2):
        t2.ok(True)
        t2.end()

    supertape.test('scope: first', fn, state=first)
    supertape.test('scope: second', fn, state=second)
    supertape.reset(state=first)
    expected = ([], ['scope: second'])
    t.deep_equal((first.tests, [case.message for case in second.tests]), expected)
    t.end()


@test('supertape: run executes only the tests of its own state')
def _(t):
    first, second = SupertapeState(), SupertapeState()

    def good(t2):
        t2.ok(True)
        t2.end()

    def bad(t2):
        t2.ok(False)
        t2.end()

    init({'quiet': True}, state=first)
    supertape.test('scope: good', good, state=first)
    supertape.test('scope: bad', bad, state=second)
    result = supertape.run(state=first)
    expected = (1, 0)
    t.deep_equal((result['passed'], result['failed']), expected)
    t.end()


@test('supertape: get_tests returns the tests of the default state')
def _(t):
    supertape.reset()

    def fn(t2):
        t2.ok(True)
        t2.end()

    supertape.test('scope: default', fn)
    result = [case.message for case in supertape.get_tests()]
    supertape.reset()
    expected = ['scope: default']
    t.deep_equal(result, expected)
    t.end()


@test('supertape: _create_local_test registers a test case in the given list')
def _(t):
    cases = []
    local_test = supertape._create_local_test(cases)
    local_test('scope: local')(lambda t2: None)
    expected = ['scope: local']
    t.deep_equal([case.message for case in cases], expected)
    t.end()


@test('supertape: _create_local_test extend registers a test case in the given list')
def _(t):
    cases = []
    local_test = supertape._create_local_test(cases)
    local_test.extend({'pos': lambda ops: ops['ok']})('scope: extended')(lambda t2: None)
    expected = ['scope: extended']
    t.deep_equal([case.message for case in cases], expected)
    t.end()


@test('supertape: default options have only keys of Options')
def _(t):
    t.deep_equal(set(_default_options()) - set(Options.__annotations__), set())
    t.end()


def _noop(t):
    t.end()


@test('supertape: test raises TypeError on an unknown option')
def _(t):
    try:
        supertape.test('scope: typo', _noop, check_assertion_count=False, state=SupertapeState())
        raised = False
    except TypeError:
        raised = True
    t.ok(raised)
    t.end()


@test('supertape: local test raises TypeError on an unknown option')
def _(t):
    local_test, _stream, _run = create_test()
    try:
        local_test('scope: typo', _noop, check_assertion_count=False)
        raised = False
    except TypeError:
        raised = True
    t.ok(raised)
    t.end()


@test('supertape: check options set the validations of the test case')
def _(t):
    state = SupertapeState()
    supertape.test(
        'scope: flags',
        _noop,
        check_duplicates=False,
        check_scopes=False,
        check_assertions_count=False,
        state=state,
    )
    expected = {'check_duplicates': False, 'check_scopes': False, 'check_assertions_count': False}
    result = state.tests[0].validations
    t.equal(result, expected)
    t.end()


@test('supertape: local test accepts the same check options')
def _(t):
    cases: list[TestCase] = []
    local_test = supertape._create_local_test(cases)
    local_test('scope: flags', _noop, check_scopes=False)
    t.not_ok(cases[0].validations['check_scopes'])
    t.end()


@test('supertape: local test validations option wins over the check options')
def _(t):
    cases: list[TestCase] = []
    local_test = supertape._create_local_test(cases)
    local_test('scope: all', _noop, validations={'check_scopes': False}, check_duplicates=False)
    expected = {'check_scopes': False}
    result = cases[0].validations
    t.deep_equal(result, expected)
    t.end()


@test('supertape: test keeps an explicit timeout')
def _(t):
    state = SupertapeState()
    supertape.test('scope: slow', _noop, timeout=10, state=state)
    result = state.tests[0].timeout
    t.equal(result, 10)
    t.end()
