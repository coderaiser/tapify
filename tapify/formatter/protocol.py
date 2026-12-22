"""Define the protocol of a formatter."""

from typing import Any, Protocol, runtime_checkable

lazy from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
    TestEvent,
)


@runtime_checkable
class Formatter(Protocol):
    """Receive one event for each hook. Return the text to write, or None."""

    def start(self, event: StartEvent, /) -> str | None: ...

    def test(self, event: TestEvent, /) -> str | None: ...

    def test_end(self, event: TestEndEvent, /) -> str | None: ...

    def success(self, event: SuccessEvent, /) -> str | None: ...

    def fail(self, event: FailEvent, /) -> str | None: ...

    def comment(self, event: CommentEvent, /) -> str | None: ...

    def end(self, event: EndEvent, /) -> str | None: ...


@runtime_checkable
class EventSink(Protocol):
    """Receive the events of one run as pairs of a name and data."""

    def emit(self, event: str, data: dict | None = None, **kwargs: Any) -> None: ...
