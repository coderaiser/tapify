import asyncio
import re
import threading

from tapify import test
from tapify.run_tests import run_tests
from tapify.test_case import TestCase


def _collect(tests):
    events = []

    class Fmt:
        def emit(self, event, data=None, **kw):
            events.append((event, data or kw))

    result = asyncio.run(run_tests(tests, formatter=Fmt()))
    return result, events


@test('run_tests: counts passes and failures')
def _(t):
    def good(t2):
        t2.ok(True)
        t2.end()

    def bad(t2):
        t2.ok(False)
        t2.end()

    tests = [
        TestCase(
            message='scope: good',
            fn=good,
            skip=False,
            only=False,
            extensions={},
            timeout=3000,
            validations={
                'check_duplicates': False,
                'check_scopes': False,
                'check_assertions_count': False,
            },
        ),
        TestCase(
            message='scope: bad',
            fn=bad,
            skip=False,
            only=False,
            extensions={},
            timeout=3000,
            validations={
                'check_duplicates': False,
                'check_scopes': False,
                'check_assertions_count': False,
            },
        ),
    ]
    result, _events = _collect(tests)
    expected = (1, 1)
    t.deep_equal((result['failed'], result['passed']), expected)
    t.end()


@test('run_tests: skips are counted not run')
def _(t):
    ran = []

    def fn(t2):
        ran.append(1)
        t2.end()

    tests = [
        TestCase(message='scope: s', fn=fn, skip=True, only=False, extensions={}, timeout=3000)
    ]
    result, _ = _collect(tests)
    expected = (1, [])
    t.deep_equal((result['skipped'], ran), expected)
    t.end()


@test('run_tests: only filters others into skipped')
def _(t):
    def fn(t2):
        t2.ok(True)
        t2.end()

    tests = [
        TestCase(message='scope: a', fn=fn, only=True, skip=False, extensions={}, timeout=3000),
        TestCase(message='scope: b', fn=fn, only=False, skip=False, extensions={}, timeout=3000),
    ]
    result, _ = _collect(tests)
    expected = (1, 1)
    t.deep_equal((result['passed'], result['skipped']), expected)
    t.end()


@test('run_tests: async test functions run')
def _(t):
    async def fn(t2):
        t2.ok(True)
        t2.end()

    tests = [
        TestCase(message='scope: async', fn=fn, skip=False, only=False, extensions={}, timeout=3000)
    ]
    result, _ = _collect(tests)
    t.equal(result['passed'], 1)
    t.end()


@test('run_tests: exception in test fails it')
def _(t):
    def fn(t2):
        raise RuntimeError('boom')

    tests = [
        TestCase(message='scope: boom', fn=fn, skip=False, only=False, extensions={}, timeout=3000)
    ]
    result, _ = _collect(tests)
    t.equal(result['failed'], 1)
    t.end()


@test('run_tests: timeout fails the test')
def _(t):
    import time

    def fn(t2):
        time.sleep(0.05)
        t2.ok(True)
        t2.end()

    tests = [
        TestCase(message='scope: slow', fn=fn, skip=False, only=False, extensions={}, timeout=10)
    ]
    result, _ = _collect(tests)
    t.equal(result['failed'], 1)
    t.end()


def _timeout_fail(at):
    import time

    def fn(t2):
        time.sleep(0.05)
        t2.ok(True)
        t2.end()

    case = TestCase(
        message='scope: slow', fn=fn, skip=False, only=False, extensions={}, timeout=10, at=at
    )
    _, events = _collect([case])
    return next(data for name, data in events if name == 'fail')


@test('run_tests: timeout reports the location of the test case')
def _(t):
    data = _timeout_fail('at /spec/a.py:7')
    result = data['at']
    expected = 'at /spec/a.py:7'
    t.equal(result, expected)
    t.end()


@test('run_tests: timeout reports the message with the limit')
def _(t):
    data = _timeout_fail('at /spec/a.py:7')
    result = data['message']
    expected = 'Timed out after 10ms'
    t.equal(result, expected)
    t.end()


@test('run_tests: timeout of a test case without a location falls back to the stack')
def _(t):
    data = _timeout_fail('')
    t.match(data['at'], re.compile(r'^at .+\.py:\d+$'))
    t.end()


@test('run_tests: is_stop runs one more test with the number of the last one')
def _(t):
    ran = []

    def fn(t2):
        ran.append(1)
        t2.ok(True)
        t2.end()

    tests = [
        TestCase(message='scope: a', fn=fn, skip=False, only=False, extensions={}, timeout=3000),
        TestCase(message='scope: b', fn=fn, skip=False, only=False, extensions={}, timeout=3000),
    ]
    import asyncio

    class Fmt:
        def emit(self, event, data=None, **kw):
            pass

    stops = [0]

    def is_stop():
        stops[0] += 1
        return True

    result = asyncio.run(run_tests(tests, formatter=Fmt(), is_stop=is_stop))
    expected = ([1], 2)
    t.deep_equal((ran, result['count']), expected)
    t.end()


@test('run_tests: duplicate validation fails the test')
def _(t):
    from tapify.validator import reset_processed, reset_validations, set_validations

    def fn(t2):
        t2.ok(True)
        t2.end()

    set_validations(
        {'check_duplicates': True, 'check_scopes': False, 'check_assertions_count': False}
    )
    reset_processed()
    tests = [
        TestCase(
            message='scope: dup',
            fn=fn,
            at='file.py:1',
            skip=False,
            only=False,
            extensions={},
            timeout=3000,
            validations={
                'check_duplicates': True,
                'check_scopes': False,
                'check_assertions_count': False,
            },
        ),
        TestCase(
            message='scope: dup',
            fn=fn,
            at='file.py:1',
            skip=False,
            only=False,
            extensions={},
            timeout=3000,
            validations={
                'check_duplicates': True,
                'check_scopes': False,
                'check_assertions_count': False,
            },
        ),
    ]
    import asyncio

    class Fmt:
        def emit(self, event, data=None, **kw):
            pass

    result = asyncio.run(run_tests(tests, formatter=Fmt()))
    reset_processed()
    set_validations({'check_duplicates': False})
    reset_validations()
    t.equal(result['failed'], 1)
    t.end()


def _def(message, fn, timeout=3000):
    return TestCase(
        message=message,
        fn=fn,
        skip=False,
        only=False,
        extensions={},
        timeout=timeout,
        validations={
            'check_duplicates': False,
            'check_scopes': False,
            'check_assertions_count': False,
        },
    )


@test('run_tests: operators of a timed out test do nothing')
def _(t):
    release = threading.Event()
    finished = threading.Event()

    def late(t2):
        release.wait(5)
        t2.ok(False)
        finished.set()

    _, events = _collect([_def('scope: late', late, timeout=50)])
    before = len(events)
    release.set()
    finished.wait(5)
    result = len(events)
    t.equal(result, before)
    t.end()


@test('run_tests: timed out async test is cancelled before the result')
def _(t):
    log = []

    async def slow(t2):
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            log.append('cancelled')
            raise

    class Fmt:
        def emit(self, event, data=None, **kw):
            log.append(event)

    asyncio.run(run_tests([_def('scope: slow', slow, timeout=50)], formatter=Fmt()))
    t.ok(log.index('cancelled') < log.index('test:end'))
    t.end()


class _Silent:
    def emit(self, event, data=None, **kw):
        pass


@test('run_tests: late result of a timed out sync test does not break the loop')
def _(t):
    release = threading.Event()
    errors = []

    def late(t2):
        release.wait(5)

    async def main():
        asyncio.get_running_loop().set_exception_handler(lambda _loop, ctx: errors.append(ctx))
        await run_tests([_def('scope: late', late, timeout=50)], formatter=_Silent())
        release.set()
        await asyncio.sleep(0.1)

    asyncio.run(main())
    expected = []
    t.deep_equal(errors, expected)
    t.end()
