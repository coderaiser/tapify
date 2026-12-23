from tapify import operator_stub as operator
from tapify import stub, test


def _called(*args, **kwargs):
    fn = stub()
    fn(*args, **kwargs)
    return fn


def _pair():
    one, two = stub().with_name('one'), stub().with_name('two')
    one()
    two()
    return one, two


@test('operator stub: called_with')
def _(t):
    t.ok(operator.called_with(_called(1, a=2), [1], kwargs={'a': 2})['is'])
    t.end()


@test('operator stub: called_with: other args')
def _(t):
    t.not_ok(operator.called_with(_called(1), [2])['is'])
    t.end()


@test('operator stub: called_with: other kwargs')
def _(t):
    t.not_ok(operator.called_with(_called(a=1), [])['is'])
    t.end()


@test('operator stub: called_with: not called')
def _(t):
    result = operator.called_with(stub(), [])
    t.match(str(result['message']), 'not called at all')
    t.end()


@test('operator stub: called_with: args are not a list')
def _(t):
    result = operator.called_with(_called(1), 1)
    t.match(str(result['message']), "Expected 'args' to be 'list'")
    t.end()


@test('operator stub: not a stub')
def _(t):
    checks = [
        operator.called(print),
        operator.not_called(print),
        operator.called_with(print, []),
        operator.called_with_no_args(print),
        operator.called_count(print, 1),
        operator.called_before(print, stub()),
        operator.called_after(stub(), print),
    ]
    found = ['Expected stub' in str(check['message']) for check in checks]
    t.deep_equal(found, [True] * len(checks))
    t.end()


@test('operator stub: called is too general')
def _(t):
    t.match(str(operator.called(stub())['message']), 'too general')
    t.end()


@test('operator stub: called_with: the types differ')
def _(t):
    t.not_ok(operator.called_with(_called(1), [1.0])['is'])
    t.end()


@test('operator stub: message is not a string')
def _(t):
    checks = [operator.not_called(stub(), [1]), operator.called_with_no_args(_called(), [1])]
    found = ['expects message to be string' in str(check['message']) for check in checks]
    expected = [True, True]
    t.deep_equal(found, expected)
    t.end()


@test('operator stub: not_called')
def _(t):
    expected = [True, False]
    t.deep_equal(
        [operator.not_called(stub())['is'], operator.not_called(_called())['is']], expected
    )
    t.end()


@test('operator stub: called_with_no_args')
def _(t):
    t.ok(operator.called_with_no_args(_called())['is'])
    t.end()


@test('operator stub: called_with_no_args: not called')
def _(t):
    t.match(str(operator.called_with_no_args(stub())['message']), 'not called at all')
    t.end()


@test('operator stub: called_count, called_once, called_twice')
def _(t):
    fn = _called()
    once = operator.called_once(fn)['is']
    fn()
    result = [once, operator.called_twice(fn)['is'], operator.called_count(fn, 2)['is']]
    expected = [True, True, True]
    t.deep_equal(result, expected)
    t.end()


@test('operator stub: called_before, called_after')
def _(t):
    one, two = _pair()
    result = [operator.called_before(one, two)['is'], operator.called_after(two, one)['is']]
    expected = [True, True]
    t.deep_equal(result, expected)
    t.end()


@test('operator stub: order: no name')
def _(t):
    result = operator.called_before(_called(), _called())
    t.match(str(result['message']), 'define name of a stub')
    t.end()


@test('operator stub: order: one is not called')
def _(t):
    one, _two = _pair()
    silent = stub().with_name('silent')
    checks = [operator.called_before(one, silent), operator.called_after(silent, one)]
    found = ["'silent' not called at all" in str(check['message']) for check in checks]
    expected = [True, True]
    t.deep_equal(found, expected)
    t.end()


@test('operator stub: called_in_order')
def _(t):
    one, two = _pair()
    result = [
        operator.called_in_order([one, two])['is'],
        operator.called_in_order([two, one])['is'],
    ]
    expected = [True, False]
    t.deep_equal(result, expected)
    t.end()


@test('operator stub: called_in_order: not called')
def _(t):
    result = operator.called_in_order([stub().with_name('a'), stub().with_name('b')])
    t.match(str(result['message']), 'not called at all')
    t.end()


@test('operator stub: called_in_order: not a list')
def _(t):
    t.match(str(operator.called_in_order(1)['message']), "Expected 'fns' to be 'list'")
    t.end()


@test('operator stub: available on t')
def _(t):
    t.called_with(_called('a'), ['a'])
    t.end()
