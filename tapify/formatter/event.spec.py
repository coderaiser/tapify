from tapify import test
from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
    TestEvent,
    from_data,
)


@test('event: from_data builds an event from a dict')
def _(t):
    result = from_data(StartEvent, {'total': 3})
    t.deep_equal(result, StartEvent(total=3))
    t.end()


@test('event: from_data ignores keys that the event does not define')
def _(t):
    result = from_data(TestEvent, {'test': 'a', 'extra': 1})
    t.deep_equal(result, TestEvent(test='a'))
    t.end()


@test('event: from_data fills missing fields with defaults')
def _(t):
    result = from_data(EndEvent, {})
    t.deep_equal(result, EndEvent(count=0, passed=0, failed=0, skipped=0))
    t.end()


@test('event: test end event has count, total, test and failed')
def _(t):
    event = TestEndEvent(count=1, total=2, test='a', failed=0)
    expected = (1, 2, 'a', 0)
    t.deep_equal((event.count, event.total, event.test, event.failed), expected)
    t.end()


@test('event: success event has count and message')
def _(t):
    result = SuccessEvent(count=1, message='m').message
    expected = 'm'
    t.equal(result, expected)
    t.end()


@test('event: comment event has message')
def _(t):
    result = CommentEvent(message='m').message
    expected = 'm'
    t.equal(result, expected)
    t.end()


@test('event: fail event has defaults for every field')
def _(t):
    event = FailEvent()
    expected = ('', 0, '', '', None, '')
    t.deep_equal(
        (event.at, event.count, event.message, event.operator, event.output, event.error_stack),
        expected,
    )
    t.end()


@test('event: fail event has no result and no expected by default')
def _(t):
    event = FailEvent()
    t.deep_equal((event.result, event.expected), (None, None))
    t.end()


@test('event: an event is immutable')
def _(t):
    event = StartEvent(total=1)
    try:
        event.total = 2  # ty: ignore[invalid-assignment]
    except AttributeError:
        t.pass_()
    t.end()
