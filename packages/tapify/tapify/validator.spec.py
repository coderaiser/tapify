from tapify import test
from tapify.test_case import TestCase, Validations, default_validations
from tapify.validator import (
    ValidatorState,
    create_validator,
    reset_processed,
    reset_validations,
    set_validations,
)


def _noop(t):
    pass


def _tests(*messages):
    return [TestCase(message=m, fn=_noop, at="file.py:1") for m in messages]


@test("validator: one assertion passes")
def _(t):
    set_validations(
        {"check_assertions_count": True, "check_duplicates": False, "check_scopes": False}
    )
    v = create_validator(tests=_tests("scope: x"))
    t.equal(v("scope: x", assertions_count=1), [])
    reset_validations()
    t.end()


@test("validator: zero assertions fails")
def _(t):
    set_validations(
        {"check_assertions_count": True, "check_duplicates": False, "check_scopes": False}
    )
    v = create_validator(tests=_tests("scope: x"))
    msg, _at = v("scope: x", assertions_count=0)
    t.match(msg, r"have none")
    reset_validations()
    t.end()


@test("validator: two assertions fails")
def _(t):
    set_validations(
        {"check_assertions_count": True, "check_duplicates": False, "check_scopes": False}
    )
    v = create_validator(tests=_tests("scope: x"))
    msg, _at = v("scope: x", assertions_count=2)
    t.match(msg, r"have more")
    reset_validations()
    t.end()


@test("validator: bad scope fails when check_scopes enabled")
def _(t):
    set_validations(
        {"check_scopes": True, "check_duplicates": False, "check_assertions_count": False}
    )
    v = create_validator(tests=_tests("no scope here"))
    msg, _at = v("no scope here", assertions_count=1)
    t.match(msg, r"Scope should be defined")
    reset_validations()
    t.end()


@test("validator: duplicates detected once")
def _(t):
    set_validations(
        {"check_duplicates": True, "check_scopes": False, "check_assertions_count": False}
    )
    reset_processed()
    v = create_validator(tests=_tests("scope: dup", "scope: dup"))
    result = v("scope: dup", assertions_count=1)
    t.ok(result, "first duplicate reported")
    reset_processed()
    reset_validations()
    t.end()


@test("validator: unknown message raises")
def _(t):
    set_validations(
        {"check_scopes": True, "check_duplicates": False, "check_assertions_count": False}
    )
    v = create_validator(tests=_tests("scope: known"))
    try:
        v("scope: unknown", assertions_count=1)
        raised = False
    except RuntimeError:
        raised = True
    t.ok(raised)
    reset_validations()
    t.end()


@test("validator: all disabled returns empty")
def _(t):
    set_validations(
        {"check_scopes": False, "check_duplicates": False, "check_assertions_count": False}
    )
    v = create_validator(tests=_tests("anything"))
    t.equal(v("anything", assertions_count=0), [])
    reset_validations()
    t.end()


@test("validator: two states do not share validations")
def _(t):
    first, second = ValidatorState(), ValidatorState()
    set_validations({"check_scopes": False}, state=first)
    t.equal((first.validations["check_scopes"], second.validations["check_scopes"]), (False, True))
    t.end()


@test("validator: two states do not share processed duplicates")
def _(t):
    first, second = ValidatorState(), ValidatorState()
    only_duplicates: Validations = {"check_scopes": False, "check_assertions_count": False}
    set_validations(only_duplicates, state=first)
    set_validations(only_duplicates, state=second)
    tests = _tests("scope: dup", "scope: dup")
    in_first = create_validator(tests=tests, state=first)("scope: dup", assertions_count=1)
    in_second = create_validator(tests=tests, state=second)("scope: dup", assertions_count=1)
    t.equal((bool(in_first), bool(in_second)), (True, True))
    t.end()


@test("validator: reset_processed clears one state only")
def _(t):
    first, second = ValidatorState(), ValidatorState()
    first.processed.add("scope: x")
    second.processed.add("scope: x")
    reset_processed(state=first)
    t.equal((first.processed, second.processed), (set(), {"scope: x"}))
    t.end()


@test("validator: reset_validations restores one state only")
def _(t):
    first, second = ValidatorState(), ValidatorState()
    set_validations({"check_scopes": False}, state=first)
    set_validations({"check_scopes": False}, state=second)
    reset_validations(state=first)
    t.equal((first.validations["check_scopes"], second.validations["check_scopes"]), (True, False))
    t.end()


@test("validator: a new state starts with the default validations")
def _(t):
    t.deep_equal(ValidatorState().validations, default_validations())
    t.end()


@test("validator: reset_validations restores the default validations")
def _(t):
    state = ValidatorState()
    set_validations({"check_scopes": False}, state=state)
    reset_validations(state=state)
    t.deep_equal(state.validations, default_validations())
    t.end()
