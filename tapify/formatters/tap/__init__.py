"""Format the events as TAP. TAP is the Test Anything Protocol."""

lazy from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
    TestEvent,
)


def fail_details(event: FailEvent) -> list[str]:
    """Return the lines of the compared values. Return no lines for the fail operator.

    The fail operator compares nothing. It has no expected value and no result.
    """
    if event.operator == 'fail':
        return []
    return [
        '    expected: |-',
        f'      {event.expected}',
        '    result: |-',
        f'      {event.result}',
    ]


def format_fail(event: FailEvent, *, with_stack: bool = True) -> str:
    """Return the text of a failed assertion. Omit the stack when with_stack is false."""
    out = [f'not ok {event.count} {event.message}', '  ---', f'    operator: {event.operator}']
    if event.output:
        out.append(event.output)
    else:
        out += fail_details(event)
    out.append(f'    {event.at}')
    if with_stack:
        out += ['    stack: |-', event.error_stack]
    out += ['  ...', '']
    return '\n'.join(out) + '\n'


class TapFormatter:
    """Write the TAP text of each event."""

    def start(self, _event: StartEvent, /) -> str:
        return 'TAP version 13\n'

    def test(self, event: TestEvent, /) -> str:
        return f'# {event.test}\n'

    def comment(self, event: CommentEvent, /) -> str:
        return f'# {event.message}\n'

    def success(self, event: SuccessEvent, /) -> str | None:
        return f'ok {event.count} {event.message}\n'

    def fail(self, event: FailEvent, /) -> str:
        return format_fail(event)

    def test_end(self, _event: TestEndEvent, /) -> None:
        return None

    def end(self, event: EndEvent, /) -> str:
        out = ['', f'1..{event.count}', f'# tests {event.count}', f'# pass {event.passed}']
        if event.skipped:
            out.append(f'# skip {event.skipped}')
        if event.failed:
            out.append(f'# fail {event.failed}')
        out.append('')
        if not event.failed:
            out += ['# ok', '']
        out.append('')
        return '\n'.join(out)


def create_formatter(**_) -> TapFormatter:
    """Return a new formatter."""
    return TapFormatter()
