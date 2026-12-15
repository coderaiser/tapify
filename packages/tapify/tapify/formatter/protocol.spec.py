import queue

from tapify import test
from tapify.emitter import _NullFormatter
from tapify.formatter import create_formatter
from tapify.formatter.protocol import EventSink
from tapify.worker import _QueueFormatter


@test("event sink: the facade of create_formatter implements the protocol")
def _(t):
    _, facade = create_formatter("tap")
    t.ok(isinstance(facade, EventSink))
    t.end()


@test("event sink: the queue formatter of the worker implements the protocol")
def _(t):
    t.ok(isinstance(_QueueFormatter(queue.Queue()), EventSink))
    t.end()


@test("event sink: the null formatter of the emitter implements the protocol")
def _(t):
    t.ok(isinstance(_NullFormatter(), EventSink))
    t.end()


@test("event sink: an object without emit does not implement the protocol")
def _(t):
    t.not_ok(isinstance(object(), EventSink))
    t.end()
