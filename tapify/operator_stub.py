"""The operators of a stub, ported from @supertape/operator-stub."""

from itertools import pairwise

from tapify.stub import is_stub
lazy from tapify.operators import deep_equal


def _failed(message):
    return {'is': False, 'output': '', 'message': message}


def _result(is_passed, message, result=None, expected=None, output=''):
    return {
        'is': is_passed,
        'result': result,
        'expected': expected,
        'message': message,
        'output': output,
    }


def _not_a_stub(*fns):
    for fn in fns:
        if not is_stub(fn):
            return _failed(f'Expected stub, but received: {fn!r}')
    return None


def called(fn):
    return _not_a_stub(fn) or _failed(
        "'t.called' is too general, looks like you need 't.called_with' or 't.called_with_no_args'"
    )


def _not_a_message(operator, message):
    if isinstance(message, str):
        return None
    return _failed(f"'t.{operator}' expects message to be string, but received: {message!r}")


def not_called(fn, message='should not be called'):
    return (
        _not_a_stub(fn)
        or _not_a_message('not_called', message)
        or _result(not fn.called, message, fn.call_count, 0)
    )


def called_with(fn, args, message="should be called with 'args'", *, kwargs=None):
    error = _not_a_stub(fn)
    if error:
        return error
    if not fn.called:
        return _failed('Expected function to be called with arguments, but not called at all')
    if not isinstance(args, list):
        return _failed(f"Expected 'args' to be 'list' but received: {args!r}")
    return deep_equal((fn.args[-1], fn.kwargs[-1]), (args, kwargs or {}), message)


def called_with_no_args(fn, message='should be called with no arguments'):
    return _not_a_message('called_with_no_args', message) or called_with(fn, [], message)


def called_count(fn, count, message='should be called'):
    return _not_a_stub(fn) or _result(fn.call_count == count, message, fn.call_count, count)


def called_once(fn, message='should be called once'):
    return called_count(fn, 1, message)


def called_twice(fn, message='should be called twice'):
    return called_count(fn, 2, message)


def _order(fns):
    """Both stubs need a name and a call before the order has a meaning."""
    error = _not_a_stub(*fns)
    if error:
        return error
    one, two = (fn.__name__ for fn in fns)
    if 'anonymous' in (one, two):
        return _failed(
            "Looks like you forget to define name of a stub, use: stub().with_name('name')"
        )
    for fn in fns:
        if not fn.called:
            return _failed(f"Expected function '{fn.__name__}' not called at all")
    return None


def called_before(fn1, fn2, message=None):
    error = _order((fn1, fn2))
    if error:
        return error
    message = message or f"should call '{fn1.__name__}' before '{fn2.__name__}'"
    return _result(fn1.called_before(fn2), message)


def called_after(fn1, fn2, message=None):
    error = _order((fn1, fn2))
    if error:
        return error
    message = message or f"should call '{fn1.__name__}' after '{fn2.__name__}'"
    return _result(fn1.called_after(fn2), message)


def called_in_order(fns, message='should call in order'):
    if not isinstance(fns, list):
        return _failed(f"Expected 'fns' to be 'list' but received: {fns!r}")
    for fn1, fn2 in pairwise(fns):
        result = called_before(fn1, fn2)
        if not result['is']:
            return result
    return _result(True, message)


OPERATORS = {
    'called': called,
    'not_called': not_called,
    'called_with': called_with,
    'called_with_no_args': called_with_no_args,
    'called_count': called_count,
    'called_once': called_once,
    'called_twice': called_twice,
    'called_before': called_before,
    'called_after': called_after,
    'called_in_order': called_in_order,
}
