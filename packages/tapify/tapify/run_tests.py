import asyncio
import contextlib
import inspect
import threading
from dataclasses import dataclass

from tapify import config
from tapify.is_debug import is_debug
from tapify.operators import init_operators
from tapify.validator import create_validator


async def run_tests(tests: list, *, formatter, is_stop=None) -> dict:

    is_stop = is_stop or (lambda: False)
    only = [t for t in tests if t.only]
    if only:
        skipped = len(tests) - len(only)
        return await _run_list(only, skipped=skipped, formatter=formatter, is_stop=is_stop)
    active = [t for t in tests if not t.skip]
    skipped = len([t for t in tests if t.skip])
    return await _run_list(active, skipped=skipped, formatter=formatter, is_stop=is_stop)


@dataclass(slots=True)
class _Counts:
    """Count the test cases of one run."""

    count: int = 0
    failed: int = 0
    passed: int = 0

    def inc_count(self) -> None:
        self.count += 1

    def inc_failed(self) -> None:
        self.failed += 1

    def inc_passed(self) -> None:
        self.passed += 1


async def _run_list(tests, *, skipped, formatter, is_stop):
    counts = _Counts()
    total = len(tests)

    formatter.emit("start", {"total": total})
    validate = create_validator(tests=tests)

    for test_def in tests:
        if is_stop():
            counts.count = total - 1
            break
        await _run_one(
            test_def,
            formatter=formatter,
            counts=counts,
            total=total,
            validate=validate,
        )

    result = {
        "count": counts.count,
        "failed": counts.failed,
        "passed": counts.passed,
        "skipped": skipped,
    }
    formatter.emit("end", result)
    return result


async def _run_one(test_def, *, formatter, counts, total, validate):
    message = test_def.message
    fn = test_def.fn
    timeout_ms = int(test_def.timeout or config.timeout())
    timeout_s = 3_000 if is_debug() else timeout_ms / 1000

    formatter.emit("test", {"test": message})

    assertions_count = [0]
    is_ended = [False]
    closed = [False]

    runner_state = {
        "formatter": formatter,
        "count": lambda: counts.count,
        "inc_count": counts.inc_count,
        "inc_passed": counts.inc_passed,
        "inc_failed": counts.inc_failed,
        "is_ended": is_ended,
        "closed": closed,
        "assertions_count": lambda: assertions_count[0],
        "inc_assertions_count": lambda: assertions_count.__setitem__(0, assertions_count[0] + 1),
    }

    t = init_operators(runner_state, extensions=test_def.extensions)

    timed_out = False
    error = None

    try:
        if inspect.iscoroutinefunction(fn):
            await asyncio.wait_for(fn(t), timeout=timeout_s)
        else:
            await asyncio.wait_for(_start_sync(fn, t), timeout=timeout_s)
    except TimeoutError:
        timed_out = True
    except Exception as e:  # noqa: BLE001 - Report every error of a test case.
        error = e

    if timed_out:
        t.fail(Exception(f"Timed out after {timeout_ms}ms"))
        t.end()
        closed[0] = True
    elif error is not None:
        t.fail(error)
        t.end()

    is_ended[0] = False  # reset — validator runs after

    if not timed_out and error is None:
        result = validate(message, assertions_count=assertions_count[0])
        if result:
            msg, at = result
            t.fail(Exception(msg), at)
            t.end()

    formatter.emit(
        "test:end",
        {
            "count": counts.count,
            "total": total,
            "test": message,
            "failed": counts.failed,
        },
    )


def _start_sync(fn, t) -> asyncio.Future:
    """Run a sync test case in a daemon thread. Return a future of the result.

    Python cannot stop a thread.
    A daemon thread does not keep the process alive after a timeout.
    """
    loop = asyncio.get_running_loop()
    done = loop.create_future()

    def _settle(setter, value):
        if not done.done():
            setter(value)

    def _notify(setter, value):
        with contextlib.suppress(RuntimeError):  # the loop is already closed
            loop.call_soon_threadsafe(_settle, setter, value)

    def _target():
        try:
            fn(t)
        except BaseException as e:  # noqa: BLE001 - Pass every error of the thread to the loop.
            _notify(done.set_exception, e)
        else:
            _notify(done.set_result, None)

    threading.Thread(target=_target, daemon=True).start()
    return done
