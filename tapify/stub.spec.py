import asyncio
import io
import sys

from tapify import stub, test
from tapify.stub import is_stub, set_log


@test('stub: returns nothing by default')
def _(t):
    t.not_ok(stub()())
    t.end()


@test('stub: calls the implementation')
def _(t):
    result = stub(lambda a: a + 1)(1)
    t.equal(result, 2)
    t.end()


@test('stub: returns')
def _(t):
    result = stub().returns('hello')()
    expected = 'hello'
    t.equal(result, expected)
    t.end()


@test('stub: returns: the implementation still runs')
def _(t):
    calls = []
    result = stub(calls.append).returns(2)(1)
    expected = (2, [1])
    t.deep_equal((result, calls), expected)
    t.end()


@test('stub: throws')
def _(t):
    fn = stub().throws(ValueError('hello'))
    try:
        fn()
    except ValueError as error:
        result = str(error)
        expected = 'hello'
        t.equal(result, expected)
    t.end()


@test('stub: resolves')
def _(t):
    result = asyncio.run(stub().resolves('hello')())
    expected = 'hello'
    t.equal(result, expected)
    t.end()


@test('stub: rejects')
def _(t):
    async def run():
        try:
            await stub().rejects(ValueError('hello'))()
        except ValueError as error:
            return str(error)

    result = asyncio.run(run())
    expected = 'hello'

    t.equal(result, expected)
    t.end()


@test('stub: records the calls')
def _(t):
    fn = stub()
    fn(1, 2)
    fn(a=3)
    result = (fn.called, fn.call_count, fn.args, fn.kwargs)
    expected = (True, 2, [[1, 2], []], [{}, {'a': 3}])
    t.deep_equal(result, expected)
    t.end()


@test('stub: not called')
def _(t):
    fn = stub()
    expected = (False, 0, [])
    t.deep_equal((fn.called, fn.call_count, fn.args), expected)
    t.end()


@test('stub: called_with: the same')
def _(t):
    fn = stub()
    fn(1, a=2)
    t.ok(fn.called_with(1, a=2))
    t.end()


def _logged(fn):
    out = []
    set_log(out.append)
    try:
        return fn(), out
    finally:
        set_log()


@test('stub: called_with: a diff')
def _(t):
    fn = stub()
    fn(1)
    result, out = _logged(lambda: fn.called_with(2))
    t.ok(not result and out)
    t.end()


@test('stub: called_with: the types differ')
def _(t):
    fn = stub()
    fn(1)
    result, _out = _logged(lambda: fn.called_with(1.0))
    t.not_ok(result)
    t.end()


@test('stub: called_with: not called')
def _(t):
    _result, out = _logged(lambda: stub().called_with(2))
    t.match(out[0], 'not called')
    t.end()


@test('stub: set_log: the default prints')
def _(t):
    previous, sys.stdout = sys.stdout, io.StringIO()
    try:
        stub().called_with()
        output = sys.stdout.getvalue()
    finally:
        sys.stdout = previous
    t.match(output, 'not called')
    t.end()


@test('stub: with_name')
def _(t):
    result = stub().with_name('load').__name__
    expected = 'load'
    t.equal(result, expected)
    t.end()


@test('stub: order of the calls')
def _(t):
    one, two = stub(), stub()
    one()
    two()
    t.ok(one.called_before(two) and two.called_after(one))
    t.end()


@test('stub: is_stub')
def _(t):
    expected = [True, False]
    t.deep_equal([is_stub(stub()), is_stub(print)], expected)
    t.end()


@test('stub: test.stub')
def _(t):
    ext = test.extend({})
    t.ok(test.stub is stub and ext.stub is stub)
    t.end()
