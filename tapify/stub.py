"""A mock function, ported from @cloudcmd/stub."""

import itertools
import sys

lazy from tapify.operators import deep_equal

__all__ = ['Stub', 'is_stub', 'set_log', 'stub']

_next_id = itertools.count(1)


def _noop(*_args, **_kwargs):
    return None


def _print(message):
    sys.stdout.write(f'{message}\n')


_log = [_print]


def set_log(log=_print):
    """Choose where 'called_with' writes its diff."""
    _log[0] = log


async def _resolved(value):
    return value


async def _rejected(error):
    raise error


class Stub:
    """Record the calls. `args` and `kwargs` have one item for each call."""

    def __init__(self, impl=_noop):
        self._impl = impl
        self._result = None
        self.__name__ = 'anonymous'
        self.args: list[list] = []
        self.kwargs: list[dict] = []
        self.call_id = 0

    @property
    def called(self) -> bool:
        return bool(self.args)

    @property
    def call_count(self) -> int:
        return len(self.args)

    def __call__(self, *args, **kwargs):
        """The implementation runs even when the result is set by 'returns' and others."""
        self.call_id = next(_next_id)
        self.args.append(list(args))
        self.kwargs.append(kwargs)
        result = self._impl(*args, **kwargs)
        return self._result() if self._result else result

    def returns(self, value):
        self._result = lambda: value
        return self

    def throws(self, error):
        def throw():
            raise error

        self._result = throw
        return self

    def resolves(self, value):
        self._result = lambda: _resolved(value)
        return self

    def rejects(self, error):
        self._result = lambda: _rejected(error)
        return self

    def with_name(self, name):
        self.__name__ = name
        return self

    def called_with(self, *args, **kwargs) -> bool:
        """Compare with the last call. Print the diff when it is not the same."""
        expected = (list(args), kwargs)
        if not self.called:
            _log[0](f'expected to call with {expected}, but not called at all')
            return False
        found = deep_equal((self.args[-1], self.kwargs[-1]), expected)
        if not found['is']:
            _log[0](found['output'])
        return found['is']

    def called_before(self, other) -> bool:
        return self.call_id < other.call_id

    def called_after(self, other) -> bool:
        return self.call_id > other.call_id


def stub(impl=_noop) -> Stub:
    return Stub(impl)


def is_stub(fn) -> bool:
    return isinstance(fn, Stub)
