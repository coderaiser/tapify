"""Format the events as JSON lines. Write only the failed test cases and the summary."""

from typing import override

from tapify.formatters.json_lines import JsonLinesFormatter
lazy from tapify.formatter.event import TestEndEvent


class JsonLinesFailFormatter(JsonLinesFormatter):
    @override
    def test_end(self, _event: TestEndEvent, /) -> None:
        return None


def create_formatter(**_) -> JsonLinesFailFormatter:
    """Return a new formatter."""
    return JsonLinesFailFormatter()
