"""Format the events as JSON lines. Write one JSON object for each line.

A line of a test case is written when the test case ends. The failed assertions and the summary
are written at the end of the run, like in supertape.
"""

import json

from tapify import config
lazy from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
    TestEvent,
)


def _j(obj) -> str:
    return json.dumps(obj, default=str) + '\n'


def _present(values: dict) -> dict:
    return {key: value for key, value in values.items() if value is not None}


class JsonLinesFormatter:
    """Keep the lines and the current test case in this instance only."""

    def __init__(self):
        self._lines: list[str] = []
        self._current = ''

    def start(self, _event: StartEvent, /) -> None:
        return None

    def success(self, _event: SuccessEvent, /) -> None:
        return None

    def comment(self, _event: CommentEvent, /) -> None:
        return None

    def test(self, event: TestEvent, /) -> None:
        self._current = event.test

    def test_end(self, event: TestEndEvent, /) -> str | None:
        if config.json_lines_fail():
            return None
        return _j(
            {
                'count': event.count,
                'total': event.total,
                'failed': event.failed,
                'test': event.test,
            }
        )

    def fail(self, event: FailEvent, /) -> None:
        values = {'result': event.result, 'expected': event.expected}
        output = {'output': event.output}
        self._lines.append(
            _j(
                {
                    'test': self._current,
                    'at': event.at,
                    'count': event.count,
                    'message': event.message,
                    'operator': event.operator,
                    **_present(values),
                    'errorStack': event.error_stack,
                    **_present(output),
                }
            )
        )

    def end(self, event: EndEvent, /) -> str:
        self._lines.append(
            _j(
                {
                    'count': event.count,
                    'passed': event.passed,
                    'failed': event.failed,
                    'skipped': event.skipped,
                }
            )
        )
        result = ''.join(self._lines)
        self._lines.clear()
        return result


def create_formatter(**_) -> JsonLinesFormatter:
    """Return a new formatter."""
    return JsonLinesFormatter()
