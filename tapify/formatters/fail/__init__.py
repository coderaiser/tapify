"""Format the events as TAP. Write only the failed test cases."""

from typing_extensions import override

from tapify.formatter.event import FailEvent, SuccessEvent, TestEvent
from tapify.formatters.tap import TapFormatter, format_fail


class FailFormatter(TapFormatter):
    """Keep the name of the current test case in this instance only."""

    def __init__(self):
        self.current = ''

    @override
    def test(self, event: TestEvent, /) -> str:
        self.current = event.test
        return ''

    @override
    def success(self, _event: SuccessEvent, /) -> None:
        return None

    @override
    def fail(self, event: FailEvent, /) -> str:
        return f'# {self.current}\n{format_fail(event)}'


def create_formatter(**_) -> FailFormatter:
    """Return a new formatter."""
    return FailFormatter()
