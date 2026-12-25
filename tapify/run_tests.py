import asyncio
import contextlib
import inspect
import threading

from tapify import config
from tapify.is_debug import is_debug
from tapify.operators import (
    NOT_AWAITED,
    error_message,
    fail,
    init_operators,
    report_failure,
)
from tapify.runner_state import Counts, RunnerState, run_state
from tapify.validator import create_validator
lazy from tapify.formatter.protocol import EventSink

_REPORTED = (Exception, SystemExit)


async def run_tests(tests: list, *, formatter: EventSink, is_stop=None) -> dict:

    is_stop = is_stop or (lambda: False)
    only = [t for t in tests if t.only]
    if only:
        skipped = len(tests) - len(only)
        run_state.only = True
        run_state.skip = bool(skipped)
        return await _run_list(only, skipped=skipped, formatter=formatter, is_stop=is_stop)
    active = [t for t in tests if not t.skip]
    skipped = len([t for t in tests if t.skip])
    run_state.only = False
    run_state.skip = bool(skipped)
    return await _run_list(active, skipped=skipped, formatter=formatter, is_stop=is_stop)


async def _run_list(tests, *, skipped, formatter: EventSink, is_stop):
    counts = Counts()
    total = len(tests)

    formatter.emit('start', {'total': total})
    validate = create_validator(tests=tests)

    for test_def in tests:
        stopping = is_stop()
        if stopping:
            counts.count = total - 1
        await _run_one(
            test_def,
            formatter=formatter,
            counts=counts,
            total=total,
            validate=validate,
        )
        if stopping:
            break

    result = {
        'count': counts.count,
        'failed': counts.failed,
        'passed': counts.passed,
        'skipped': skipped,
    }
    formatter.emit('end', result)
    run_state.fail = bool(counts.failed)
    return result


async def _run_one(test_def, *, formatter: EventSink, counts, total, validate):
    message = test_def.message
    fn = test_def.fn
    timeout_ms = int(test_def.timeout or config.timeout())
    timeout_s = 3_000 if is_debug() else timeout_ms / 1000

    formatter.emit('test', {'test': message})

    state = RunnerState(formatter=formatter, counts=counts)

    t = init_operators(state, extensions=test_def.extensions)

    timed_out = False
    error = None
    try:
        running = _guard(fn(t)) if inspect.iscoroutinefunction(fn) else _start_sync(fn, t)
        error = await asyncio.wait_for(running, timeout=timeout_s)
    except TimeoutError:
        timed_out = True

    not_awaited = [pending for pending in state.pending if not pending.awaited]
    for pending in not_awaited:
        pending.close()

    if timed_out:
        report_failure(state, f'Timed out after {timeout_ms}ms', at=test_def.at)
        state.closed = True
    elif error is not None:
        report_failure(
            state,
            error_message(error),
            at=test_def.at,
            stack=fail(error)['stack'],
        )
    elif not_awaited:
        report_failure(state, NOT_AWAITED, at=test_def.at)

    state.is_ended = False

    if not timed_out and error is None:
        result = validate(message, assertions_count=state.assertions_count)
        if result:
            msg, at = result
            report_failure(state, msg, at=at)

    formatter.emit(
        'test:end',
        {
            'count': counts.count,
            'total': total,
            'test': message,
            'failed': counts.failed,
        },
    )


async def _guard(running) -> BaseException | None:
    try:
        await running
    except _REPORTED as e:
        return e
    return None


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
        with contextlib.suppress(RuntimeError):
            loop.call_soon_threadsafe(_settle, setter, value)

    def _target():
        try:
            fn(t)
        except _REPORTED as e:
            _notify(done.set_result, e)
        except BaseException as e:  # noqa: BLE001 - Pass every error of the thread to the loop.
            _notify(done.set_exception, e)
        else:
            _notify(done.set_result, None)

    threading.Thread(target=_target, daemon=True).start()
    return done
