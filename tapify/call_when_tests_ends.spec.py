from tapify import test
from tapify.supertape import SupertapeState, call_when_tests_ends, get_when_tests_ends
from tapify.test_case import TestCase


def _check():
    return 0


def _on(_name):
    return True


def _off(_name):
    return False


def _case(*, skip=False, only=False):
    return TestCase(message='a: b', fn=_check, skip=skip, only=only, extensions={})


def _registered(*tests, is_set=_on, names=('HOOK',)):
    state = SupertapeState(tests=list(tests))
    for name in names:
        call_when_tests_ends(name, _check, is_set=is_set, state=state)
    return get_when_tests_ends(state=state)


@test('call-when-tests-ends: env is set')
def _(t):
    result = _registered(_case())
    expected = [_check]
    t.deep_equal(result, expected)
    t.end()


@test('call-when-tests-ends: no env')
def _(t):
    result = _registered(_case(), is_set=_off)
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('call-when-tests-ends: the same name registers once')
def _(t):
    result = _registered(names=('HOOK', 'HOOK'))
    expected = [_check]
    t.deep_equal(result, expected)
    t.end()


@test('call-when-tests-ends: skip')
def _(t):
    result = _registered(_case(skip=True))
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('call-when-tests-ends: only')
def _(t):
    result = _registered(_case(only=True))
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('call-when-tests-ends: reset')
def _(t):
    state = SupertapeState()
    call_when_tests_ends('HOOK', _check, is_set=_on, state=state)
    state.reset()
    result = get_when_tests_ends(state=state)
    expected = []
    t.deep_equal(result, expected)
    t.end()
