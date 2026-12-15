"""Format the events as TAP. Omit the stack of a failed assertion."""

from formatter_tap import TapFormatter, format_fail
from tapify.formatter.event import FailEvent


class ShortFormatter(TapFormatter):
    def fail(self, event: FailEvent, /) -> str:
        return format_fail(event, with_stack=False)


def create_formatter(**_) -> ShortFormatter:
    """Return a new formatter."""
    return ShortFormatter()
