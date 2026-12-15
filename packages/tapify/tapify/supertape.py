import asyncio
import io
import sys
from dataclasses import dataclass, field
from functools import wraps

from tapify import config
from tapify.formatter import create_formatter
from tapify.run_tests import run_tests
from tapify.stack import get_at
from tapify.test_case import TestCase, default_validations


def _default_options() -> dict:
    return {"format": "tap"}


@dataclass(slots=True)
class SupertapeState:
    tests: list[TestCase] = field(default_factory=list)
    options: dict = field(default_factory=_default_options)

    def reset(self) -> None:
        """Clear the test cases and the options of this state only."""
        self.tests.clear()
        self.options.clear()
        self.options.update(_default_options())


_default_state = SupertapeState()


def init(options: dict, *, state: SupertapeState = _default_state):
    state.options.update(options)


def get_options(*, state: SupertapeState = _default_state) -> dict:
    return dict(state.options)


def get_tests(*, state: SupertapeState = _default_state) -> list[TestCase]:
    return state.tests


def reset(*, state: SupertapeState = _default_state) -> None:
    """Clear the test cases and the options of one state. Spec files use it between runs."""
    state.reset()


def test(message: str, fn=None, *, state: SupertapeState = _default_state, **options):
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


test.only = lambda msg, fn=None, **o: test(msg, fn, only=True, **o)
test.skip = lambda msg, fn=None, **o: test(msg, fn, skip=True, **o)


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
        @wraps(fn)
        def proxy(t, *args, **kwargs):
            class _Stub:
                def __getattr__(self, name):
                    if name in overrides:
                        base = getattr(t, name)
                        return lambda *a, **kw: overrides[name](base, *a, **kw)
                    return getattr(t, name)

            return fn(_Stub(), *args, **kwargs)

        proxy.__tapify_stub__ = overrides
        return proxy

    return decorator


def _create_extend(base_test):
    def extend(extensions: dict):
        def _merge(o):
            merged = dict(extensions)
            merged.update(o.pop("extensions", {}))
            o["extensions"] = merged

        def extended(msg, fn=None, **o):
            _merge(o)
            return base_test(msg, fn, **o)

        def only(msg, fn=None, **o):
            _merge(o)
            return base_test(msg, fn, only=True, **o)

        def skip(msg, fn=None, **o):
            _merge(o)
            return base_test(msg, fn, skip=True, **o)

        extended.only = only
        extended.skip = skip
        extended.extend = _create_extend(extended)
        return extended

    return extend


test.extend = _create_extend(test)


def _create_local_test(tests: list):
    """Return a test function that registers the test cases in the given list.

    The test function does not touch the default state.
    """

    def local_test(message, fn=None, **opts):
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

    local_test.skip = lambda msg, fn=None, **o: local_test(msg, fn, skip=True, **o)
    local_test.only = lambda msg, fn=None, **o: local_test(msg, fn, only=True, **o)
    local_test.extend = _create_extend(local_test)
    return local_test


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
