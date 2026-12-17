from tapify import test
from tapify.operators import (
    OperatorResult,
    deep_equal,
    equal,
    fail,
    match,
    not_deep_equal,
    not_equal,
    not_match,
    not_ok,
    ok,
    pass_,
)

_REQUIRED = {"is", "message"}

_CASES = (
    ("ok", lambda: ok(1)),
    ("not_ok", lambda: not_ok(0)),
    ("equal", lambda: equal(1, 1)),
    ("not_equal", lambda: not_equal(1, 2)),
    ("deep_equal", lambda: deep_equal([1], [1])),
    ("not_deep_equal", lambda: not_deep_equal([1], [2])),
    ("pass", pass_),
    ("fail", lambda: fail(Exception("x"))),
    ("match", lambda: match("a", "a")),
    ("not_match", lambda: not_match("a", "b")),
)


def _register_case(name, call):
    @test(f"operator result: {name} returns the keys of OperatorResult")
    def _(t):
        keys = set(call())
        expected = (set(), set())
        t.deep_equal((keys - set(OperatorResult.__annotations__), _REQUIRED - keys), expected)
        t.end()


for _name, _call in _CASES:
    _register_case(_name, _call)
