import inspect
import json
import math
import pathlib
import re
import traceback
import types
import typing
from typing import Any, TypedDict
lazy from collections.abc import Callable

from deepdiff import DeepDiff
from deepdiff.operator import BaseOperator

from tapify.diff import diff as _diff
from tapify.format import format_output
from tapify.operator_stub import OPERATORS as _STUB_OPERATORS
from tapify.stack import filter_frames, get_at, get_stack, is_internal
lazy from tapify.runner_state import RunnerState

OperatorResult = TypedDict(
    'OperatorResult',
    {
        'is': bool,
        'message': str | BaseException,
        'result': Any,
        'expected': Any,
        'output': str,
        'stack': str,
        'at': str,
    },
    total=False,
)
"""Name the keys that an operator returns. The key `is` is a keyword: use the functional syntax."""


_OPAQUE = (pathlib.PurePath, types.GenericAlias, type(typing.List[int]))  # noqa: UP006


class _CompareByEquality(BaseOperator):
    """Compare a path and a generic alias with `==`: DeepDiff walks their internals."""

    def match(self, level) -> bool:
        return isinstance(level.t1, _OPAQUE) and isinstance(level.t2, _OPAQUE)

    def normalize_value_for_hashing(self, parent, obj):  # noqa: ARG002
        return obj

    def give_up_diffing(self, level, diff_instance) -> bool:
        if level.t1 != level.t2:
            diff_instance.custom_report_result('values_changed', level, {})
        return True


def _deep_is(result, expected) -> bool:
    """Structural equality: same types recursively, same values."""
    if type(result) is not type(expected):
        return False
    return not DeepDiff(
        result,
        expected,
        ignore_nan_inequality=True,
        zip_ordered_iterables=True,
        custom_operators=[_CompareByEquality(types=None)],
    )


_UNESCAPED = re.compile(r'(?<!\\)([\^()\[])')


_PRIMITIVES = (int, str, bytes, complex)


def _is_same(result, expected) -> bool:
    if type(result) is not type(expected):
        return False
    if not isinstance(result, float):
        return result is expected or (isinstance(result, _PRIMITIVES) and result == expected)
    if math.isnan(result) or math.isnan(expected):
        return math.isnan(result) and math.isnan(expected)
    return result == expected and math.copysign(1, result) == math.copysign(1, expected)


def ok(result, message='should be truthy') -> OperatorResult:
    return {'is': bool(result), 'expected': True, 'result': result, 'message': message}


def not_ok(result, message='should be falsy') -> OperatorResult:
    return {'is': not result, 'expected': False, 'result': result, 'message': message}


def equal(result, expected, message='should equal') -> OperatorResult:
    is_eq = _is_same(result, expected)
    output = (
        '' if is_eq else (_diff(expected, result) or '    result: values not equal, but deepEqual')
    )
    return {
        'is': is_eq,
        'result': result,
        'expected': expected,
        'message': message,
        'output': output,
    }


def not_equal(result, expected, message='should not equal') -> OperatorResult:
    is_eq = _is_same(result, expected)
    output = (
        ''
        if not is_eq
        else (_diff(expected, result) or '    result: values are equal, but deepEqual')
    )
    return {
        'is': not is_eq,
        'result': result,
        'expected': expected,
        'message': message,
        'output': output,
    }


def deep_equal(result, expected, message='should deep equal') -> OperatorResult:
    is_eq = _deep_is(result, expected)
    output = '' if is_eq else _diff(expected, result)
    return {
        'is': is_eq,
        'result': result,
        'expected': expected,
        'message': message,
        'output': output,
    }


def not_deep_equal(result, expected, message='should not deep equal') -> OperatorResult:
    is_eq = _deep_is(result, expected)
    output = '' if not is_eq else _diff(expected, result)
    return {
        'is': not is_eq,
        'result': result,
        'expected': expected,
        'message': message,
        'output': output,
    }


def pass_(message='(unnamed assert)') -> OperatorResult:
    return {'is': True, 'output': '', 'message': message}


def fail(error, at='') -> OperatorResult:

    frames = traceback.extract_tb(getattr(error, '__traceback__', None))
    kept = [frame for frame in frames if not is_internal(frame.filename)]
    stack = ''.join(traceback.format_list(filter_frames(kept))) if kept else ''
    return {'is': False, 'stack': stack, 'output': '', 'message': error, 'at': at}


def _compile(pattern) -> re.Pattern | OperatorResult:
    """Return the compiled pattern, or the failed result when the pattern is not valid."""
    if not pattern or not isinstance(pattern, (str, re.Pattern)):
        return fail(Exception('pattern should be a str or re.Pattern'))
    if isinstance(pattern, re.Pattern):
        return pattern
    try:
        return re.compile(_UNESCAPED.sub(r'\\\1', pattern))
    except re.error as e:
        return fail(e)


def match(result, pattern, message='should match') -> OperatorResult:
    rx = _compile(pattern)
    if not isinstance(rx, re.Pattern):
        return rx
    return {
        'is': rx.search(result) is not None,
        'result': result,
        'expected': pattern,
        'message': message,
    }


def not_match(result, pattern, message='should not match') -> OperatorResult:
    rx = _compile(pattern)
    if not isinstance(rx, re.Pattern):
        return rx
    return {
        'is': rx.search(result) is None,
        'result': result,
        'expected': pattern,
        'message': message,
    }


def end() -> OperatorResult:
    return {}


_OPERATORS: dict[str, Callable[..., OperatorResult | None]] = {
    'ok': ok,
    'not_ok': not_ok,
    'equal': equal,
    'not_equal': not_equal,
    'deep_equal': deep_equal,
    'not_deep_equal': not_deep_equal,
    'pass': pass_,
    'pass_': pass_,
    'fail': fail,
    'match': match,
    'not_match': not_match,
    'end': end,
    **_STUB_OPERATORS,
}


_NOTHING = '☝️ Looks like operator returns nothing, it will always fail'
_FUNCTION = "☝️ Looks like operator returns function, it will always fail: '{}'"
NOT_AWAITED = "☝️ Looks like 'async' operator called without 'await'"


def report_failure(state: RunnerState, message: str, *, at: str, stack: str = '') -> None:
    failure: OperatorResult = {
        'is': False,
        'message': message,
        'at': at,
        'stack': stack or f'Error: {message}',
        'output': '',
    }
    _run('fail', state, failure)


def _invalid(value) -> OperatorResult:
    message = _FUNCTION.format(value.__name__) if inspect.isfunction(value) else _NOTHING
    return fail(message)


def _report(name: str, state: RunnerState, test_state) -> None:
    if isinstance(test_state, dict) and 'is' in test_state:
        _run(name, state, test_state)
        return
    _run('fail', state, _invalid(test_state))


class _Awaited:
    def __init__(self, name: str, result, state: RunnerState):
        self._name = name
        self._result = result
        self._state = state
        self.awaited = False

    async def _resolve(self) -> None:
        _report(self._name, self._state, await self._result)

    def __await__(self):
        self.awaited = True
        return self._resolve().__await__()

    def close(self) -> None:
        if inspect.iscoroutine(self._result):
            self._result.close()


def _stringify(value) -> str:
    try:
        plain = json.loads(json.dumps(value, default=str), parse_constant=lambda _: None)
    except TypeError, ValueError, RecursionError:
        plain = str(value)
    return json.dumps(plain, separators=(',', ':'), ensure_ascii=False)


def _camel(name: str) -> str:
    head, *tail = name.rstrip('_').split('_')
    return head + ''.join(map(str.capitalize, tail))


def error_message(message) -> str:
    if not isinstance(message, BaseException):
        return str(message)
    kind = type(message)
    name = 'Error' if kind is Exception else kind.__name__
    return f'{name}: {message}' if str(message) else name


def _run(name: str, state: RunnerState, test_state: OperatorResult) -> None:
    state.counts.inc_count()
    count = state.counts.count
    fmt = state.formatter

    if test_state.get('is'):
        state.counts.inc_passed()
        fmt.emit('success', {'count': count, 'message': test_state.get('message', '')})
        return

    state.counts.inc_failed()
    at = test_state.get('at') or get_at()
    error_stack = test_state.get('stack') or get_stack() or at
    fmt.emit(
        'fail',
        {
            'count': count,
            'message': error_message(test_state.get('message', '')),
            'operator': _camel(name),
            **{
                key: _stringify(test_state[key])
                for key in ('result', 'expected')
                if key in test_state
            },
            'output': test_state.get('output'),
            'error_stack': format_output(error_stack),
            'at': at,
        },
    )


class _Operators:
    def __init__(self, state: RunnerState, extensions):
        self._state = state
        self.comment = self._make_comment()
        for name, pure_fn in _OPERATORS.items():
            setattr(self, name, _make_operator(name, pure_fn, state))
        for name, factory in (extensions or {}).items():
            ext_fn = factory(_OPERATORS)
            setattr(self, name, _make_operator(name, ext_fn, state, external=True))

    def __getattr__(self, name: str):
        """Satisfy the type checker: every real attribute is set in `__init__`.

        Python calls `__getattr__` only when normal lookup already failed.
        """
        raise AttributeError(name)

    def _make_comment(self):
        state = self._state

        def comment(message: str) -> None:
            for line in message.splitlines():
                stripped = line.strip().lstrip('#').strip()
                state.formatter.emit('comment', {'message': stripped})

        return comment


def _at_operator(name: str) -> str:
    line = traceback.extract_stack(limit=2)[0].lineno
    return f'at Object.{_camel(name)} ({__file__}:{line})'


def _make_operator(name, pure_fn, state: RunnerState, external=False):
    def wrapper(*args, **kwargs):
        if state.closed:
            return None

        if name == 'end':
            if state.is_ended:
                _run(
                    'fail',
                    state,
                    fail(
                        "Cannot use a couple 't.end()' operators in one test",
                        at=_at_operator(name),
                    ),
                )
                return None
            state.is_ended = True
            return None

        state.assertions_count += 1

        if state.is_ended:
            _run(
                'fail',
                state,
                fail("Cannot run assertions after 't.end()' called", at=_at_operator(name)),
            )
            return None

        result = pure_fn(*args, **kwargs)

        if external and inspect.isawaitable(result):
            pending = _Awaited(name, result, state)
            state.pending.append(pending)
            return pending

        _report(name, state, result)
        return None

    return wrapper


def init_operators(state: RunnerState, extensions=None) -> _Operators:
    return _Operators(state, extensions)
