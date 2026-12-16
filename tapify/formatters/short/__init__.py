"""Format the events as TAP. Omit the stack of a failed assertion."""

from typing_extensions import override

from tapify.formatter.event import FailEvent
from tapify.formatters.tap import TapFormatter, format_fail


class ShortFormatter(TapFormatter):
    @override
    def fail(self, event: FailEvent, /) -> str:
        return format_fail(event, with_stack=False)


def create_formatter(**_) -> ShortFormatter:
    """Return a new formatter."""
    return ShortFormatter()
