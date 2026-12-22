import sys

from tapify.errors import AsyncWithoutAwaitError
from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
    TestEvent,
    from_data,
)

_EVENTS = {
    'start': ('start', StartEvent),
    'test': ('test', TestEvent),
    'test:end': ('test_end', TestEndEvent),
    'success': ('success', SuccessEvent),
    'fail': ('fail', FailEvent),
    'comment': ('comment', CommentEvent),
    'end': ('end', EndEvent),
}


def _noop(_event) -> None:
    return None


def _idle() -> None:
    return None


class Harness:
    def __init__(self, module, stream=None):
        self._hooks = self._prepare(module)
        self._stream = stream or sys.stdout
        self._ended = False

    @staticmethod
    def _prepare(module) -> dict:
        """Fill the missing hooks with no-ops. Support the create_formatter() protocol."""
        provider = module.create_formatter() if hasattr(module, 'create_formatter') else module
        hooks = {
            hook_name: getattr(provider, hook_name, None) or _noop
            for hook_name, _ in _EVENTS.values()
        }
        hooks['tick'] = getattr(provider, 'tick', None) or _idle
        return hooks

    def tick(self) -> None:
        self._hooks['tick']()

    def write(self, event: str, data: dict):
        if self._ended:
            raise AsyncWithoutAwaitError
        entry = _EVENTS.get(event)
        if not entry:
            return
        hook_name, event_type = entry
        result = self._hooks[hook_name](from_data(event_type, data))
        if result and self._stream:
            self._write_safe(result)
            if hasattr(self._stream, 'flush'):
                self._stream.flush()
        if event == 'end':
            self._ended = True

    def _write_safe(self, result):
        """Write the result. Replace the characters that a console cannot encode.

        An example is a Windows console with the cp1252 encoding and an emoji.
        """
        try:
            self._stream.write(result)
        except UnicodeEncodeError:
            encoding = getattr(self._stream, 'encoding', None) or 'utf-8'
            safe = result.encode(encoding, errors='replace').decode(encoding)
            self._stream.write(safe)

    def pipe(self, stream):
        self._stream = stream
