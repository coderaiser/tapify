"""Format the events as TAP. Write only the failed test cases."""

from formatter_tap import TapFormatter, format_fail
from tapify.formatter.event import FailEvent, SuccessEvent, TestEvent


class FailFormatter(TapFormatter):
    """Keep the name of the current test case in this instance only."""

    def __init__(self):
        self.current = ""

    def test(self, event: TestEvent, /) -> str:
        self.current = event.test
        return ""

    def success(self, _event: SuccessEvent, /) -> None:
        return None

    def fail(self, event: FailEvent, /) -> str:
        return f"# {self.current}\n{format_fail(event)}"


def create_formatter(**_) -> FailFormatter:
    """Return a new formatter."""
    return FailFormatter()
