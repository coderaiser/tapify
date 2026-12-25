"""Define one event type for each hook of a formatter."""

from dataclasses import dataclass, fields
from typing import Any


@dataclass(frozen=True, slots=True)
class StartEvent:
    total: int = 0


@dataclass(frozen=True, slots=True)
class TestEvent:
    test: str = ''


@dataclass(frozen=True, slots=True)
class TestEndEvent:
    count: int = 0
    total: int = 0
    test: str = ''
    failed: int = 0


@dataclass(frozen=True, slots=True)
class SuccessEvent:
    count: int = 0
    message: str = ''


@dataclass(frozen=True, slots=True)
class FailEvent:
    at: str = ''
    count: int = 0
    message: str = ''
    operator: str = ''
    result: Any = None
    expected: Any = None
    output: str | None = None
    error_stack: str = ''


@dataclass(frozen=True, slots=True)
class CommentEvent:
    message: str = ''


@dataclass(frozen=True, slots=True)
class EndEvent:
    count: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0


Event = StartEvent | TestEvent | TestEndEvent | SuccessEvent | FailEvent | CommentEvent | EndEvent


def from_data(event_type: type[Event], data: dict) -> Event:
    """Return an event of the given type. Ignore the keys that the event does not define."""
    names = {field.name for field in fields(event_type)}
    return event_type(**{key: value for key, value in data.items() if key in names})
