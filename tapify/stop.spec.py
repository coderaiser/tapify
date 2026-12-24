import signal
import threading
from typing import Any
from unittest import mock

from tapify import test
from tapify.stop import stop_on_interrupt


class _Signals:
    """Replace signal.signal. The tests run in a thread, and a thread cannot set a handler."""

    def __init__(self):
        self.handler: Any = 'previous'
        self.calls = []

    def __call__(self, number, handler):
        previous = self.handler
        self.handler = handler
        self.calls.append((number, handler))
        return previous


@test('stop: is_stop is false before Ctrl+C')
def _(t):
    with mock.patch.object(signal, 'signal', _Signals()), stop_on_interrupt() as is_stop:
        result = is_stop()
    t.not_ok(result)
    t.end()


@test('stop: Ctrl+C sets is_stop and does not raise')
def _(t):
    fake = _Signals()
    with mock.patch.object(signal, 'signal', fake), stop_on_interrupt() as is_stop:
        fake.handler(signal.SIGINT, None)
        result = is_stop()
    t.ok(result)
    t.end()


@test('stop: the second Ctrl+C changes nothing')
def _(t):
    fake = _Signals()
    with mock.patch.object(signal, 'signal', fake), stop_on_interrupt() as is_stop:
        first = fake.handler
        first(signal.SIGINT, None)
        fake.handler(signal.SIGINT, None)
        result = (fake.handler is first, is_stop())
    expected = (True, True)
    t.deep_equal(result, expected)
    t.end()


@test('stop: the previous handler comes back')
def _(t):
    fake = _Signals()
    with mock.patch.object(signal, 'signal', fake), stop_on_interrupt():
        pass
    result = fake.handler
    expected = 'previous'
    t.equal(result, expected)
    t.end()


@test('stop: the default handler comes back when the previous one is not from Python')
def _(t):
    fake = _Signals()
    fake.handler = None
    with mock.patch.object(signal, 'signal', fake), stop_on_interrupt():
        pass
    result = fake.handler
    t.equal(result, signal.SIG_DFL)
    t.end()


@test('stop: a thread that is not the main thread never stops')
def _(t):
    results = []

    def work():
        with stop_on_interrupt() as is_stop:
            results.append(is_stop())

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    expected = [False]
    t.deep_equal(results, expected)
    t.end()
