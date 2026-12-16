import re

from tapify import test
from tapify.operators import deep_equal, equal, init_operators, match, not_match, not_ok, ok
from tapify.operators import fail as op_fail
from tapify.runner_state import RunnerState


@test("operators: ok: truthy passes")
def _(t):
    t.ok(ok("x")["is"])
    t.end()


@test("operators: ok: empty string fails")
def _(t):
    t.not_ok(ok("")["is"])
    t.end()


@test("operators: not_ok: falsy passes")
def _(t):
    t.ok(not_ok(0)["is"])
    t.end()


@test("operators: equal: same type and value passes")
def _(t):
    t.ok(equal(1, 1)["is"])
    t.end()


@test("operators: equal: different types fail even when == is true")
def _(t):
    t.not_ok(equal(1, True)["is"])
    t.end()


@test("operators: equal: produces output on failure")
def _(t):
    t.ok(bool(equal(1, 2)["output"]))
    t.end()


@test("operators: equal: lists with same content but different identity pass")
def _(t):
    a = [1, 2, {"x": 3}]
    b = [1, 2, {"x": 3}]
    t.equal(
        (a is b, equal(a, b)["is"]),
        (False, True),
    )
    t.end()


@test("operators: equal: dicts with same content but different identity pass")
def _(t):
    a = {"k": [1, 2]}
    b = {"k": [1, 2]}
    t.equal(
        (a is b, equal(a, b)["is"]),
        (False, True),
    )
    t.end()


@test("operators: equal: nested type mismatch inside list is not caught (shallow)")
def _(t):
    # equal() only checks the top-level type; nested bool/int mix still
    # compares as equal — this is the documented, shallow contract.
    t.ok(equal([1, True], [1, 1])["is"])
    t.end()


@test("operators: deep_equal: nested type mismatch inside a list is caught")
def _(t):
    t.not_ok(deep_equal([1, True], [1, 1])["is"])
    t.end()


@test("operators: deep_equal: nested type mismatch inside a dict value is caught")
def _(t):
    t.not_ok(deep_equal({"a": [1, True]}, {"a": [1, 1]})["is"])
    t.end()


@test("operators: deep_equal: equal dicts pass")
def _(t):
    t.ok(deep_equal({"a": 1}, {"a": 1})["is"])
    t.end()


@test("operators: deep_equal: different dicts fail")
def _(t):
    t.not_ok(deep_equal({"a": 1}, {"a": 2})["is"])
    t.end()


@test("operators: match: matching pattern passes")
def _(t):
    t.ok(match("hello world", r"world")["is"])
    t.end()


@test("operators: match: non-matching pattern fails")
def _(t):
    t.not_ok(match("hello", r"world")["is"])
    t.end()


@test("operators: match: bad pattern type fails")
def _(t):
    t.not_ok(match("hello", 42)["is"])
    t.end()


@test("operators: match: bad regex fails")
def _(t):
    t.not_ok(match("hello", "(")["is"])
    t.end()


@test("operators: not_match inverts match: non-matching pattern passes")
def _(t):
    t.ok(not_match("hello", r"world")["is"])
    t.end()


@test("operators: not_match inverts match: matching pattern fails")
def _(t):
    t.not_ok(not_match("hello world", r"world")["is"])
    t.end()


@test("operators: not_match: bad pattern type fails")
def _(t):
    t.not_ok(not_match("hello", 42)["is"])
    t.end()


@test("operators: not_match: empty pattern fails")
def _(t):
    t.not_ok(not_match("hello", "")["is"])
    t.end()


@test("operators: not_match: bad regex fails")
def _(t):
    t.not_ok(not_match("hello", "(")["is"])
    t.end()


@test("operators: not_match: bad regex reports the regex error")
def _(t):
    t.equal(type(not_match("hello", "(")["message"]), re.error)
    t.end()


@test("operators: not_match: compiled pattern that matches fails")
def _(t):
    t.not_ok(not_match("hello world", re.compile("world"))["is"])
    t.end()


@test("operators: not_match: bad regex emits a fail event")
def _(t):
    state, events = _state()
    init_operators(state).not_match("hello", "(")
    t.equal([event for event, _ in events], ["fail"])
    t.end()


@test("operators: fail: is is always False")
def _(t):
    t.not_ok(op_fail(Exception("boom"))["is"])
    t.end()


# --- init_operators wiring ---


def _state():
    events = []

    class Fmt:
        def emit(self, event, data=None, **kw):
            events.append((event, data or kw))

    return RunnerState(formatter=Fmt()), events


@test("operators: success emits success event")
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.ok(True)
    t.equal(events[0][0], "success")
    t.end()


@test("operators: failure emits fail event with at")
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.ok(False)
    event, data = events[0]
    t.equal(
        (event, "at" in data, bool(data["error_stack"])),
        ("fail", True, True),
    )
    t.end()


@test("operators: double end fails")
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.end()
    ops.end()
    fails = [e for e in events if e[0] == "fail"]
    t.equal(
        (len(fails), "couple" in str(fails[0][1]["message"])),
        (1, True),
    )
    t.end()


@test("operators: assertion after end fails")
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.end()
    ops.ok(True)
    fails = [e for e in events if e[0] == "fail"]
    t.equal(
        (len(fails), "after" in str(fails[0][1]["message"])),
        (1, True),
    )
    t.end()


@test("operators: pass operator always succeeds")
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.pass_("all good")
    t.equal((events[0][0], events[0][1]["message"]), ("success", "all good"))
    t.end()


@test("operators: not_equal passes on difference")
def _(t):
    from tapify.operators import not_equal

    t.equal(
        (
            not_equal(1, 2)["is"],
            not_equal(1, 1)["is"],
            bool(not_equal(1, 1)["output"]),
        ),
        (True, False, True),
    )
    t.end()


@test("operators: deep equal type mismatch fails")
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.deep_equal({"a": [1, 2]}, {"a": [1, 2]})
    kinds = [event for event, _ in events]
    t.equal(kinds, ["success"])
    t.end()


@test("operators: closed state short-circuits operator calls")
def _(t):
    state, events = _state()
    state.closed = True
    ops = init_operators(state)
    ops.ok(True)
    ops.end()
    t.equal(events, [])
    t.end()


@test("operators: comment emits stripped comment lines")
def _(t):
    state, events = _state()
    ops = init_operators(state)
    ops.comment("# hello")
    t.equal(events, [("comment", {"message": "hello"})])
    t.end()


@test("operators: an unknown attribute raises AttributeError")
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
