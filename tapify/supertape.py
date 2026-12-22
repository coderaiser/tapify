import asyncio
import io
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial, wraps
from typing import TextIO, TypedDict, TypeVar, cast, overload

from tapify import config
from tapify.formatter import create_formatter
from tapify.run_tests import run_tests
from tapify.stack import get_at
from tapify.test_case import TestCase, Validations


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
    return {'format': 'tap'}


@dataclass(slots=True)
class SupertapeState:
    tests: list[TestCase] = field(default_factory=list)
    options: Options = field(default_factory=_default_options)
    when_tests_ends: dict[str, Callable[[], int | None]] = field(default_factory=dict)

    def reset(self) -> None:
        """Clear the test cases, the hooks and the options of this state only."""
        self.tests.clear()
        self.when_tests_ends.clear()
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


def call_when_tests_ends(
    name: str,
    fn: Callable[[], int | None],
    *,
    is_set: Callable[[str], bool] = config.is_set,
    state: SupertapeState = _default_state,
) -> None:
    """Call 'fn' after the run, when the environment variable 'name' is set."""
    if is_set(name):
        state.when_tests_ends[name] = fn


def get_when_tests_ends(
    *, state: SupertapeState = _default_state
) -> list[Callable[[], int | None]]:
    """Return no hook for a partial run: a skip or an only hides tests."""
    if any(test_case.skip or test_case.only for test_case in state.tests):
        return []
    return list(state.when_tests_ends.values())


TestFunction = TypeVar('TestFunction', bound=Callable[..., object])


class TestFn:
    """Register test cases. Call `.only`, `.skip` or `.extend` for the matching behavior.

    `register(message, fn, **options)` receives the final, merged options and does the
    actual registration. `extensions` holds the operator extensions this test function
    was built with, merged in order by every `.extend()` call that produced it.

    Each overload states one of the two calling forms: pass the test function directly,
    or omit it and use the return value as a decorator. Both forms keep the test
    function's own signature in the result.
    """

    def __init__(self, register: Callable[..., object], extensions: dict | None = None):
        self._register = register
        self._extensions = extensions or {}

    @overload
    def __call__(self, message: str, fn: TestFunction, **options: object) -> TestFunction: ...
    @overload
    def __call__(
        self, message: str, fn: None = None, **options: object
    ) -> Callable[[TestFunction], TestFunction]: ...

    def __call__(self, message: str, fn=None, **options):
        if self._extensions:
            merged = dict(self._extensions)
            merged.update(options.pop('extensions', {}))
            options['extensions'] = merged
        return self._register(message, fn, **options)

    @overload
    def only(self, message: str, fn: TestFunction, **options: object) -> TestFunction: ...
    @overload
    def only(
        self, message: str, fn: None = None, **options: object
    ) -> Callable[[TestFunction], TestFunction]: ...

    def only(self, message: str, fn=None, **options):
        return self(message, fn, only=True, **options)

    @overload
    def skip(self, message: str, fn: TestFunction, **options: object) -> TestFunction: ...
    @overload
    def skip(
        self, message: str, fn: None = None, **options: object
    ) -> Callable[[TestFunction], TestFunction]: ...

    def skip(self, message: str, fn=None, **options):
        return self(message, fn, skip=True, **options)

    def extend(self, extensions: dict) -> TestFn:
        merged = dict(self._extensions)
        merged.update(extensions)
        return TestFn(self._register, merged)


def _register_in(  # noqa: PLR0913 - One keyword per option of a test case.
    tests: list[TestCase],
    message: str,
    fn=None,
    *,
    skip: bool = False,
    only: bool = False,
    timeout: int | None = None,
    check_duplicates: bool = True,
    check_scopes: bool = True,
    check_assertions_count: bool = True,
    validations: Validations | None = None,
    extensions: dict | None = None,
):
    """Register a test case in the given list. Return the decorator, or the function."""

    def _reg(fn):
        tests.append(
            TestCase(
                message=message,
                fn=fn,
                skip=skip,
                only=only,
                extensions={} if extensions is None else extensions,
                at=get_at(),
                validations=validations
                if validations is not None
                else {
                    'check_duplicates': check_duplicates,
                    'check_scopes': check_scopes,
                    'check_assertions_count': check_assertions_count,
                },
                timeout=config.timeout() if timeout is None else timeout,
            )
        )
        return fn

    if fn is not None:
        return _reg(fn)
    return _reg


def _register(message: str, fn=None, *, state: SupertapeState = _default_state, **options):
    return _register_in(state.tests, message, fn, **options)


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


def stub(overrides: dict) -> Callable[[TestFunction], TestFunction]:
    """Return a decorator. The decorated function receives a proxy of `t`.

    The proxy replaces each operator that `overrides` names.
    Each override receives the original operator as its first argument.
    The proxy accepts the same arguments as the decorated function and keeps its signature.

    Example:

        @test.stub({'ok': lambda ok: ok(True)})
        def _(t):
            t.ok('ignored')
            t.end()
    """

    def decorator(fn: TestFunction) -> TestFunction:
        return cast('TestFunction', _StubProxy(fn, overrides))

    return decorator


def _create_local_test(tests: list) -> TestFn:
    """Return a test function that registers the test cases in the given list.

    The test function does not touch the default state.
    """
    return TestFn(partial(_register_in, tests))


def create_test(
    *, test_format: str = 'tap', formatter=None, stream: TextIO | None = None
) -> tuple[TestFn, TextIO, Callable[[], None]]:
    """Return (test_fn, stream, run).

    Isolated: do not touch the default state.
    Formatter spec tests use it.
    The stream is an io.StringIO. The run function is synchronous. It calls asyncio.run.
    """
    local_tests: list[TestCase] = []
    buf = stream or io.StringIO()
    harness, facade = create_formatter(formatter or test_format)
    harness.pipe(buf)

    def run() -> None:
        asyncio.run(run_tests(local_tests, formatter=facade))

    return _create_local_test(local_tests), buf, run


def create_stream(*, state: SupertapeState = _default_state):
    """Return the harness of the current format. The CLI pipes it to stdout."""
    harness, _ = create_formatter(state.options.get('format', 'tap'))
    return harness


def run(*, state: SupertapeState = _default_state):
    """Run all test cases of one state. Return the result as a dict."""
    harness, facade = create_formatter(state.options.get('format', 'tap'))
    quiet = state.options.get('quiet', False)
    stream = io.StringIO() if quiet else (state.options.get('stream') or sys.stdout)
    harness.pipe(stream)
    return asyncio.run(run_tests(state.tests, formatter=facade))
