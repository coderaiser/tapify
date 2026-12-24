"""Draw a progress bar on stderr. Write the TAP text at the end.

The bar follows the cli-progress library:

- The bar fills the terminal width minus the width of the text.
- The bar hides the cursor while it runs (hideCursor: true).
- The bar clears the line at the end (clearOnComplete: true).
- The text shows a red count of failed assertions. It shows 👌 while no assertion failed.
"""

import os
import shutil
import sys
import time
import unicodedata
from contextlib import suppress
from typing import Any, Protocol

from tapify import config
from tapify.formatters.tap import fail_details
lazy from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
    TestEvent,
)

OK = '👌'
FRAME_SECONDS = 0.1


def bar_color_red(count: int) -> str:
    """Return the count in red. Return the plain count when stderr is not a terminal."""
    if sys.stderr.isatty():
        return f'\x1b[31m{count}\x1b[39m'
    return str(count)


class _Stream(Protocol):
    """A stream the bar can write progress to: `sys.stderr`, an `io.StringIO`, or `_Devnull`."""

    def write(self, s: str, /) -> object: ...

    def flush(self) -> object: ...

    def isatty(self) -> bool: ...


class _Devnull:
    def write(self, _s: str, /) -> None:
        return None

    def flush(self) -> None:
        return None

    def isatty(self) -> bool:
        return False


def _devnull() -> _Stream:
    return _Devnull()


def _get_stream(total=None) -> _Stream:
    return select_stream(
        total, minimum=config.progress_bar_min(), force=config.progress_bar_force()
    )


def select_stream(total, *, minimum: int, force: str | None) -> _Stream:
    is_enough = (total or 0) >= minimum
    is_ci = config.is_ci()
    stderr: _Stream = sys.stderr

    if force == '0':
        return _devnull()
    if force == '1':
        return stderr
    if is_enough and not is_ci:
        return stderr
    return _devnull()


def _format_ok() -> str:
    emulator = config.terminal_emulator()
    spaces = ' ' if 'JetBrains' in emulator else ''
    return f'# ✅{spaces} ok'


def _color_fn(color: str):
    if not sys.stderr.isatty():
        return lambda s: s
    if color.startswith('#'):
        r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
        prefix = f'\x1b[38;2;{r};{g};{b}m'
        return lambda s: f'{prefix}{s}\x1b[39m'
    named = {
        'red': '\x1b[31m',
        'green': '\x1b[32m',
        'yellow': '\x1b[33m',
        'blue': '\x1b[34m',
        'magenta': '\x1b[35m',
        'cyan': '\x1b[36m',
    }
    prefix = named.get(color, '')
    return lambda s: f'{prefix}{s}\x1b[39m' if prefix else s


def _visible_len(s: str) -> int:
    """Return the display width of the text. A wide character or an emoji takes 2 columns."""
    return sum(2 if unicodedata.east_asian_width(c) in 'WF' or ord(c) > _MAX_BMP else 1 for c in s)


def _truncate(s: str, limit: int) -> str:
    """Cut the text to fit the limit. Mark the cut with an ellipsis."""
    if limit <= 0:
        return ''
    out = ''
    for c in s:
        if _visible_len(out) + _visible_len(c) > limit - 1:
            return out + '…'
        out += c
    return out


_BAR_SIZE = 40
_MIN_BAR = 10
_MIN_NAME = 10
_MAX_BMP = 0xFFFF


def _columns(stream: Any) -> int:
    """Return the width of the terminal that the bar is drawn on.

    $COLUMNS can be stale or belong to another terminal. The terminal itself knows the width.
    """
    if stream.isatty():
        with suppress(OSError, ValueError, AttributeError):
            return os.get_terminal_size(stream.fileno()).columns
    return shutil.get_terminal_size().columns


def _render_bar(  # noqa: PLR0913 - Each argument is one part of the line.
    count, done, color, test='', failed=0, *, width=None, clock=''
) -> str:
    width = width or shutil.get_terminal_size().columns
    bar_color = _color_fn(color)
    count = max(int(count or 0), 1)
    done = min(max(int(done or 0), 0), count)
    percent = int(done * 100 / count)
    failed_part = bar_color_red(failed) if failed else OK
    time_part = f'{clock} | ' if clock else ''
    prefix = f'{percent}% | {failed_part} | {done}/{count} | {time_part}'
    widest = f'100% | {OK} | {count}/{count} | {time_part}'
    bar_width = min(_BAR_SIZE, max(width - _visible_len(widest) - _MIN_NAME - 2, _MIN_BAR))
    room = width - bar_width - _visible_len(prefix) - 2
    if _visible_len(test) > room:
        test = _truncate(test, room)
    filled = int(bar_width * done / count)
    bar = bar_color('█' * filled) + '░' * (bar_width - filled)
    return f'{bar} {prefix}{test}'


class ProgressBarFormatter:
    """Draw a progress bar and write the TAP text at the end.

    Each instance keeps its own state.
    """

    def __init__(self, color: str | None = None):
        self._color = color or config.progress_bar_color()
        self._total = 0
        self._store = ''
        self._lines: list[str] = []
        self._current_test = ''
        self._done = 0
        self.renders: list[str] = []
        self._pending: tuple[_Stream, str] | None = None
        self._drawn = float('-inf')
        self._select_stream = None
        self._with_stack = config.progress_bar_stack

    def _get_stream(self, total) -> _Stream:
        select = self._select_stream or _get_stream
        return select(total)

    def _render(self, total: int, failed: int, stream: _Stream, clock: str = '') -> str:
        return _render_bar(
            total,
            self._done,
            self._color,
            self._current_test,
            failed,
            width=_columns(stream),
            clock=clock,
        )

    def start(self, event: StartEvent, /) -> None:
        self._total = event.total
        self._done = 0
        self._lines.clear()
        self.renders.clear()
        self._pending = None
        self._drawn = float('-inf')
        self._lines.append('TAP version 13')
        stream = self._get_stream(event.total)
        if stream.isatty():
            stream.write('\x1b[?25l\x1b[?7l')
            stream.flush()

    def test(self, event: TestEvent, /) -> None:
        self._store = f'# {event.test}'
        self._current_test = event.test

    def test_end(self, event: TestEndEvent, /) -> None:
        self._done += 1
        total = event.total or self._total
        stream = self._get_stream(total)
        rendered = self._render(total, event.failed, stream)
        self.renders.append(rendered)
        if not stream.isatty():
            stream.write('\r' + rendered)
            return
        self._pending = (stream, rendered)
        self.tick()

    def tick(self) -> None:
        now = time.monotonic()
        if not self._pending or now - self._drawn < FRAME_SECONDS:
            return
        stream, rendered = self._pending
        self._pending = None
        self._drawn = now
        stream.write('\r' + rendered + '\x1b[K')
        stream.flush()

    def success(self, _event: SuccessEvent, /) -> None:
        return None

    def comment(self, event: CommentEvent, /) -> None:
        self._lines.append(f'# {event.message}')

    def fail(self, event: FailEvent, /) -> None:
        out = [
            '',
            self._store,
            f'❌ not ok {event.count} {event.message}',
            '  ---',
            f'    operator: {event.operator}',
        ]
        if event.output:
            out.append(event.output)
        else:
            out += fail_details(event)
        out.append(f'    {event.at}')
        if self._with_stack():
            out += ['    stack: |-', event.error_stack]
        out += ['  ...', '']
        self._lines.append('\n'.join(out))

    def end(self, event: EndEvent, /) -> str:
        self._drawn = float('-inf')
        self.tick()
        stream = self._get_stream(self._total)
        if stream.isatty():
            stream.write('\r\x1b[2K\x1b[?7h\x1b[?25h')
            stream.flush()
        self._lines.append('')
        self._lines.append(f'1..{event.count}')
        self._lines.append(f'# tests {event.count}')
        self._lines.append(f'# pass {event.passed}')
        if event.skipped:
            self._lines.append(f'# ⚠️ skip {event.skipped}')
        self._lines.append('')
        if event.failed:
            self._lines.append(f'# ❌ fail {event.failed}')
        else:
            self._lines.append(_format_ok())
        self._lines.extend(['', ''])
        result = '\r' + '\n'.join(self._lines)
        self._lines.clear()
        return result


def create_formatter(color: str | None = None) -> ProgressBarFormatter:
    """Return a new formatter. Each formatter has its own state."""
    return ProgressBarFormatter(color)
