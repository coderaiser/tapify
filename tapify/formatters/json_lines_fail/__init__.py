"""Format the events as JSON lines. Write only the failed test cases and the summary."""

import json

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


class JsonLinesFailFormatter:
    """Keep the lines and the current test case in this instance only.

    Write no line for a passed test case.
    """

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

    def test_end(self, _event: TestEndEvent, /) -> None:
        return None

    def fail(self, event: FailEvent, /) -> None:
        self._lines.append(
            _j(
                {
                    'test': self._current,
                    'at': event.at,
                    'count': event.count,
                    'message': event.message,
                    'operator': event.operator,
                    'result': event.result,
                    'expected': event.expected,
                    'errorStack': event.error_stack,
                    'output': event.output,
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


def create_formatter(**_) -> JsonLinesFailFormatter:
    """Return a new formatter."""
    return JsonLinesFailFormatter()
