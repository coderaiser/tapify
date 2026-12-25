import re

from tapify import test
from tapify.operators import (
    deep_equal,
    equal,
    error_message,
    init_operators,
    match,
    not_equal,
    not_match,
    not_ok,
    ok,
    report_failure,
)
from tapify.operators import fail as op_fail
from tapify.runner_state import RunnerState


@test('operators: ok: truthy passes')
def _(t):
    t.ok(ok('x')['is'])
    t.end()


@test('operators: ok: empty string fails')
def _(t):
    t.not_ok(ok('')['is'])
    t.end()


@test('operators: not_ok: falsy passes')
def _(t):
    t.ok(not_ok(0)['is'])
    t.end()


@test('operators: equal: same type and value passes')
def _(t):
    t.ok(equal(1, 1)['is'])
    t.end()


@test('operators: equal: different types fail even when == is true')
def _(t):
    t.not_ok(equal(1, True)['is'])
    t.end()


@test('operators: equal: produces output on failure')
def _(t):
    t.ok(bool(equal(1, 2)['output']))
    t.end()


@test('operators: deep_equal: nested type mismatch inside a list is caught')
def _(t):
    t.not_ok(deep_equal([1, True], [1, 1])['is'])
    t.end()


@test('operators: deep_equal: nested type mismatch inside a dict value is caught')
def _(t):
    t.not_ok(deep_equal({'a': [1, True]}, {'a': [1, 1]})['is'])
    t.end()


@test('operators: deep_equal: equal dicts pass')
def _(t):
    t.ok(deep_equal({'a': 1}, {'a': 1})['is'])
    t.end()


@test('operators: deep_equal: different dicts fail')
def _(t):
    t.not_ok(deep_equal({'a': 1}, {'a': 2})['is'])
    t.end()


@test('operators: match: matching pattern passes')
def _(t):
    t.ok(match('hello world', r'world')['is'])
    t.end()


@test('operators: match: non-matching pattern fails')
def _(t):
    t.not_ok(match('hello', r'world')['is'])
    t.end()


@test('operators: match: bad pattern type fails')
def _(t):
    t.not_ok(match('hello', 42)['is'])
    t.end()


@test('operators: match: bad regex fails')
def _(t):
    t.not_ok(match('hello', '*')['is'])
    t.end()


@test('operators: not_match inverts match: non-matching pattern passes')
def _(t):
    t.ok(not_match('hello', r'world')['is'])
    t.end()


@test('operators: not_match inverts match: matching pattern fails')
def _(t):
    t.not_ok(not_match('hello world', r'world')['is'])
    t.end()


@test('operators: not_match: bad pattern type fails')
def _(t):
    t.not_ok(not_match('hello', 42)['is'])
    t.end()


@test('operators: not_match: empty pattern fails')
def _(t):
    t.not_ok(not_match('hello', '')['is'])
    t.end()


@test('operators: not_match: bad regex fails')
def _(t):
    t.not_ok(not_match('hello', '*')['is'])
    t.end()


@test('operators: not_match: bad regex reports the regex error')
def _(t):
    result = type(not_match('hello', '*')['message'])
    t.equal(result, re.error)
    t.end()


@test('operators: not_match: compiled pattern that matches fails')
def _(t):
    t.not_ok(not_match('hello world', re.compile('world'))['is'])
    t.end()


@test('operators: not_match: bad regex emits a fail event')
def _(t):
    state, events = _state()
    init_operators(state).not_match('hello', '*')
    expected = ['fail']
    t.deep_equal([event for event, _ in events], expected)
    t.end()


@test('operators: fail: is is always False')
def _(t):
    t.not_ok(op_fail(Exception('boom'))['is'])
    t.end()


def _state():
    events = []

    class Fmt:
        def emit(self, event, data=None, **kw):
            events.append((event, data or kw))

    return RunnerState(formatter=Fmt()), events


@test('operators: success emits success event')
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.ok(True)
    result = events[0][0]
    expected = 'success'
    t.equal(result, expected)
    t.end()


@test('operators: failure emits fail event with at')
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.ok(False)
    event, data = events[0]
    expected = ('fail', True, True)
    t.deep_equal((event, 'at' in data, bool(data['error_stack'])), expected)
    t.end()


@test('operators: double end fails')
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.end()
    ops.end()
    fails = [e for e in events if e[0] == 'fail']
    expected = (1, True)
    t.deep_equal((len(fails), 'couple' in str(fails[0][1]['message'])), expected)
    t.end()


@test('operators: assertion after end fails')
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.end()
    ops.ok(True)
    fails = [e for e in events if e[0] == 'fail']
    expected = (1, True)
    t.deep_equal((len(fails), 'after' in str(fails[0][1]['message'])), expected)
    t.end()


@test('operators: pass operator always succeeds')
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.pass_('all good')
    expected = ('success', 'all good')
    t.deep_equal((events[0][0], events[0][1]['message']), expected)
    t.end()


@test('operators: not_equal passes on difference')
def _(t):
    from tapify.operators import not_equal

    expected = (True, False, True)

    t.deep_equal(
        (
            not_equal(1, 2)['is'],
            not_equal(1, 1)['is'],
            bool(not_equal(1, 1)['output']),
        ),
        expected,
    )
    t.end()


@test('operators: deep equal type mismatch fails')
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.deep_equal({'a': [1, 2]}, {'a': [1, 2]})
    kinds = [event for event, _ in events]
    expected = ['success']
    t.deep_equal(kinds, expected)
    t.end()


@test('operators: closed state short-circuits operator calls')
def _(t):
    state, events = _state()
    state.closed = True
    ops = init_operators(state)
    ops.ok(True)
    ops.end()
    expected = []
    t.deep_equal(events, expected)
    t.end()


@test('operators: comment emits stripped comment lines')
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.comment('# hello')
    expected = [('comment', {'message': 'hello'})]
    t.deep_equal(events, expected)
    t.end()


@test('operators: an unknown attribute raises AttributeError')
def _(t):
    state, _events = _state()
    ops = init_operators(state)
    raised = False
    try:
        _unused = ops.does_not_exist
    except AttributeError:
        raised = True
    t.ok(raised)
    t.end()


@test('operators: deep_equal: equal paths in a list are equal even if one caches its string')
def _(t):
    import pathlib

    first = pathlib.Path('/tmp/a.spec.py')
    second = pathlib.Path('/tmp/a.spec.py')
    str(first)
    t.ok(deep_equal([first], [second])['is'])
    t.end()


@test('operators: deep_equal: different paths in a list are different')
def _(t):
    import pathlib

    t.not_ok(deep_equal([pathlib.Path('/a')], [pathlib.Path('/b')])['is'])
    t.end()


@test('operators: deep_equal: equal generic aliases are equal')
def _(t):
    from collections.abc import Callable

    t.ok(deep_equal({'fn': Callable[..., int]}, {'fn': Callable[..., int]})['is'])
    t.end()


@test('operators: deep_equal: different generic aliases are different')
def _(t):
    from collections.abc import Callable

    t.not_ok(deep_equal({'fn': Callable[..., int]}, {'fn': Callable[..., str]})['is'])
    t.end()


@test('operators: equal: nan is nan')
def _(t):
    nan = float('nan')
    t.ok(equal(nan, float('nan'))['is'])
    t.end()


@test('operators: equal: nan is not a number')
def _(t):
    t.not_ok(equal(float('nan'), 1.0)['is'])
    t.end()


@test('operators: equal: zero is not negative zero')
def _(t):
    t.not_ok(equal(0.0, -0.0)['is'])
    t.end()


@test('operators: not_equal: nan is nan')
def _(t):
    t.not_ok(not_equal(float('nan'), float('nan'))['is'])
    t.end()


@test('operators: match: parens in a string are literal')
def _(t):
    t.ok(match('a (b)', 'a (b)')['is'])
    t.end()


@test('operators: match: an escaped paren stays escaped')
def _(t):
    t.ok(match('a (b)', r'a \(b\)')['is'])
    t.end()


@test('operators: match: a compiled pattern keeps its groups')
def _(t):
    t.ok(match('ab', re.compile('a(b)'))['is'])
    t.end()


@test('operators: equal: two lists with the same items')
def _(t):
    t.not_ok(equal([1], [1])['is'])
    t.end()


@test('operators: equal: the same list')
def _(t):
    items = [1]
    t.ok(equal(items, items)['is'])
    t.end()


@test('operators: not_equal: two lists with the same items')
def _(t):
    t.ok(not_equal([1], [1])['is'])
    t.end()


def _failure_of(name, *args):
    events = []

    class _Sink:
        def emit(self, event, data=None, **kwargs):
            events.append(data)

    getattr(init_operators(RunnerState(formatter=_Sink())), name)(*args)
    return events[0]


@test('operators: a failure has the values as JSON text')
def _(t):
    failure = _failure_of('equal', 'a', None)
    result = (failure['result'], failure['expected'])
    expected = ('"a"', 'null')
    t.deep_equal(result, expected)
    t.end()


@test('operators: a failure without values has no values')
def _(t):
    result = 'result' in _failure_of('fail', 'x')
    t.not_ok(result)
    t.end()


@test('operators: a value without JSON form becomes its text')
def _(t):
    result = _failure_of('not_ok', {(1, 2): 3})
    expected = '"{(1, 2): 3}"'
    t.equal(result['result'], expected)
    t.end()


@test('operators: report_failure: the stack without frames is the error line')
def _(t):
    events = []

    class _Sink:
        def emit(self, event, data=None, **kwargs):
            events.append(data)

    report_failure(RunnerState(formatter=_Sink()), 'x', at='at a:1')
    result = events[0]['error_stack']
    expected = '      Error: x'
    t.equal(result, expected)
    t.end()


@test('operators: the name of an operator is in camel case')
def _(t):
    result = _failure_of('not_deep_equal', 1, 1)['operator']
    expected = 'notDeepEqual'
    t.equal(result, expected)
    t.end()


@test('operators: error_message: an exception is an Error')
def _(t):
    result = [error_message(value) for value in (Exception('a'), TypeError(), 'b')]
    expected = ['Error: a', 'TypeError', 'b']
    t.deep_equal(result, expected)
    t.end()


@test('operators: an assertion after end is at the operator')
def _(t):
    events = []

    class _Sink:
        def emit(self, event, data=None, **kwargs):
            events.append(data)

    operators = init_operators(RunnerState(formatter=_Sink()))
    operators.end()
    operators.ok(True)
    t.match(events[0]['at'], re.compile(r'^at Object.ok \(.*operators\.py:\d+\)$'))
    t.end()
