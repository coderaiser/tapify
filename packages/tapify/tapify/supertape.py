import asyncio
import io
import sys
from dataclasses import dataclass, field
from functools import wraps
from typing import TextIO, TypedDict

from tapify import config
from tapify.formatter import create_formatter
from tapify.run_tests import run_tests
from tapify.stack import get_at
from tapify.test_case import TestCase, default_validations


class Options(TypedDict, total=False):
    """Name the options of a state. The CLI sets them with `init`."""

    format: str
    run: bool
    quiet: bool
    stream: TextIO
    check_duplicates: bool
    check_scopes: bool
    check_assertions_count: bool


def _default_options() -> Options:
    return {"format": "tap"}


@dataclass(slots=True)
class SupertapeState:
    tests: list[TestCase] = field(default_factory=list)
    options: Options = field(default_factory=_default_options)

    def reset(self) -> None:
        """Clear the test cases and the options of this state only."""
        self.tests.clear()
        self.options = _default_options()


_default_state = SupertapeState()


def init(options: Options, *, state: SupertapeState = _default_state):
    state.options.update(options)


def get_options(*, state: SupertapeState = _default_state) -> Options:
    return state.options.copy()


def get_tests(*, state: SupertapeState = _default_state) -> list[TestCase]:
    return state.tests


def reset(*, state: SupertapeState = _default_state) -> None:
    """Clear the test cases and the options of one state. Spec files use it between runs."""
    state.reset()


class TestFn:
    """Register test cases. Call `.only`, `.skip` or `.extend` for the matching behavior.

    `register(message, fn, **options)` receives the final, merged options and does the
    actual registration. `extensions` holds the operator extensions this test function
    was built with, merged in order by every `.extend()` call that produced it.
    """

    def __init__(self, register, extensions: dict | None = None):
        self._register = register
        self._extensions = extensions or {}

    def __call__(self, message: str, fn=None, **options):
        if self._extensions:
            merged = dict(self._extensions)
            merged.update(options.pop("extensions", {}))
            options["extensions"] = merged
        return self._register(message, fn, **options)

    def only(self, message: str, fn=None, **options):
        return self(message, fn, only=True, **options)

    def skip(self, message: str, fn=None, **options):
        return self(message, fn, skip=True, **options)

    def extend(self, extensions: dict) -> "TestFn":
        merged = dict(self._extensions)
        merged.update(extensions)
        return TestFn(self._register, merged)


def _register(message: str, fn=None, *, state: SupertapeState = _default_state, **options):
    def _reg(fn):
        state.tests.append(
            TestCase(
                message=message,
                fn=fn,
                skip=options.get("skip", False),
                only=options.get("only", False),
                extensions=options.get("extensions", {}),
                at=get_at(),
                validations={
                    "check_duplicates": options.get("check_duplicates", True),
                    "check_scopes": options.get("check_scopes", True),
                    "check_assertions_count": options.get("check_assertions_count", True),
                },
                timeout=options.get("timeout", config.timeout()),
            )
        )
        return fn

    if fn is not None:
        return _reg(fn)
    return _reg


test = TestFn(_register)


class _StubProxy:
    """Callable returned by `stub()`'s decorator. Carries `__tapify_stub__`."""

    def __init__(self, fn, overrides: dict):
        self._fn = fn
        self.__tapify_stub__ = overrides
        wraps(fn)(self)

    def __call__(self, t, *args, **kwargs):
        overrides = self.__tapify_stub__
        fn = self._fn

        class _Stub:
            def __getattr__(self, name):
                if name in overrides:
                    base = getattr(t, name)
                    return lambda *a, **kw: overrides[name](base, *a, **kw)
                return getattr(t, name)

        return fn(_Stub(), *args, **kwargs)


def stub(overrides: dict):
    """Return a decorator. The decorated function receives a proxy of `t`.

    The proxy replaces each operator that `overrides` names.
    Each override receives the original operator as its first argument.

    Example:

        @test.stub({'ok': lambda ok: ok(True)})
        def _(t):
            t.ok('ignored')
            t.end()
    """

    def decorator(fn):
        return _StubProxy(fn, overrides)

    return decorator


def _create_local_test(tests: list) -> TestFn:
    """Return a test function that registers the test cases in the given list.

    The test function does not touch the default state.
    """

    def register(message, fn=None, **opts):
        def _reg(fn):
            tests.append(
                TestCase(
                    message=message,
                    fn=fn,
                    skip=opts.get("skip", False),
                    only=opts.get("only", False),
                    extensions=opts.get("extensions", {}),
                    at=get_at(),
                    validations=opts.get("validations", default_validations()),
                    timeout=opts.get("timeout", config.timeout()),
                )
            )
            return fn

        if fn is not None:
            return _reg(fn)
        return _reg

    return TestFn(register)


def create_test(*, test_format="tap", formatter=None, stream=None):
    """Return (test_fn, stream, run).

    Isolated: do not touch the default state.
    Formatter spec tests use it.
    The stream is an io.StringIO. The run function is synchronous. It calls asyncio.run.
    """
    local_tests: list[TestCase] = []
    buf = stream or io.StringIO()
    harness, facade = create_formatter(formatter or test_format)
    harness.pipe(buf)

    def run():
        asyncio.run(run_tests(local_tests, formatter=facade))

    return _create_local_test(local_tests), buf, run


def create_stream(*, state: SupertapeState = _default_state):
    """Return the harness of the current format. The CLI pipes it to stdout."""
    harness, _ = create_formatter(state.options.get("format", "tap"))
    return harness


def run(*, state: SupertapeState = _default_state):
    """Run all test cases of one state. Return the result as a dict."""
    harness, facade = create_formatter(state.options.get("format", "tap"))
    quiet = state.options.get("quiet", False)
    stream = io.StringIO() if quiet else (state.options.get("stream") or sys.stdout)
    harness.pipe(stream)
    return asyncio.run(run_tests(state.tests, formatter=facade))
