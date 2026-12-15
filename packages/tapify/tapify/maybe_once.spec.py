from tapify import test
from tapify.maybe_once import maybe_once


@test("maybe_once: first call executes fn")
def _(t):
    calls = []
    f = maybe_once(lambda: calls.append(1))
    f()
    t.equal(calls, [1])
    t.end()


@test("maybe_once: second call is no-op")
def _(t):
    calls = []
    f = maybe_once(lambda: calls.append(1))
    f()
    f()
    t.equal(calls, [1])
    t.end()


@test("maybe_once: disable_once allows every call")
def _(t):
    calls = []
    f = maybe_once(lambda: calls.append(1))
    f.disable_once()
    f()
    f()
    f.enable_once()
    t.equal(calls, [1, 1])
    t.end()


@test("maybe_once: disable_once of one function does not affect another")
def _(t):
    first_calls, second_calls = [], []
    first = maybe_once(lambda: first_calls.append(1))
    second = maybe_once(lambda: second_calls.append(1))
    first.disable_once()
    first()
    first()
    second()
    second()
    t.equal((first_calls, second_calls), ([1, 1], [1]))
    t.end()


@test("maybe_once: enable_once of one function restores only that function")
def _(t):
    first_calls, second_calls = [], []
    first = maybe_once(lambda: first_calls.append(1))
    second = maybe_once(lambda: second_calls.append(1))
    first.disable_once()
    second.disable_once()
    first.enable_once()
    first()
    first()
    second()
    second()
    t.equal((first_calls, second_calls), ([1], [1, 1]))
    t.end()
