import time
from typing import override

from tapify import config
from tapify.formatters.progress_bar import ProgressBarFormatter, select_stream
lazy from tapify.formatter.event import StartEvent


def _time_stream(total):
    return select_stream(total, minimum=config.time_min(), force=config.time_force())


class TimeFormatter(ProgressBarFormatter):
    def __init__(self, color: str | None = None):
        super().__init__(color or config.time_color())
        self._started = 0.0
        self._shown = ''
        self._last: tuple[int, int] = (0, 0)
        self._select_stream = _time_stream
        self._with_stack = config.time_stack

    def _clock(self) -> str:
        minutes, seconds = divmod(int(time.monotonic() - self._started), 60)
        return f'{config.time_clock()} {minutes:02}:{seconds:02}'

    @override
    def _render(self, total, failed, stream, clock=''):
        self._shown = self._clock()
        self._last = (total, failed)
        return super()._render(total, failed, stream, self._shown)

    @override
    def start(self, event: StartEvent, /) -> None:
        self._started = time.monotonic()
        self._last = (event.total, 0)
        super().start(event)

    @override
    def tick(self) -> None:
        total, failed = self._last
        stream = self._get_stream(total)
        if stream.isatty() and self._shown and self._clock() != self._shown:
            self._pending = (stream, self._render(total, failed, stream))
        super().tick()


def create_formatter(color: str | None = None) -> TimeFormatter:
    return TimeFormatter(color)
