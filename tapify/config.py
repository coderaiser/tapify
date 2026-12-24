"""Read the environment variables of tapify.

Each accessor reads the environment at call time.
Each accessor returns a value of one fixed type.
"""

import os

DEFAULT_TIMEOUT_MS = 3000
DEFAULT_PROGRESS_BAR_MIN = 100
DEFAULT_PROGRESS_BAR_COLOR = '#f9d472'
DEFAULT_TIME_MIN = 100
DEFAULT_TIME_COLOR = '#218bff'
DEFAULT_TIME_CLOCK = '⏳'


def _int(name: str, default: int) -> int:
    value = os.environ.get(name)
    return default if value is None else int(value)


def _flag(name: str, *, default: bool) -> bool:
    """Return the default when the variable is absent. Return false for "0"."""
    value = os.environ.get(name)
    return default if value is None else value != '0'


def is_set(name: str) -> bool:
    return bool(os.environ.get(name))


def timeout() -> int:
    """Return the timeout of a test case in milliseconds."""
    return _int('TAPIFY_TIMEOUT', DEFAULT_TIMEOUT_MS)


def check_skipped() -> bool:
    return _flag('TAPIFY_CHECK_SKIPPED', default=False)


def check_duplicates() -> bool:
    return _flag('TAPIFY_CHECK_DUPLICATES', default=True)


def check_scopes() -> bool:
    return _flag('TAPIFY_CHECK_SCOPES', default=True)


def check_assertions_count() -> bool:
    return _flag('TAPIFY_CHECK_ASSERTIONS_COUNT', default=True)


def is_ci() -> bool:
    return bool(os.environ.get('CI'))


def progress_bar_min() -> int:
    """Return the minimum count of test cases that shows the progress bar."""
    return _int('TAPIFY_PROGRESS_BAR_MIN', DEFAULT_PROGRESS_BAR_MIN)


def progress_bar_force() -> str | None:
    return os.environ.get('TAPIFY_PROGRESS_BAR')


def terminal_emulator() -> str:
    return os.environ.get('TERMINAL_EMULATOR', '')


def progress_bar_color() -> str:
    return os.environ.get('TAPIFY_PROGRESS_BAR_COLOR', DEFAULT_PROGRESS_BAR_COLOR)


def progress_bar_stack() -> bool:
    return _flag('TAPIFY_PROGRESS_BAR_STACK', default=True)


def time_min() -> int:
    return _int('TAPIFY_TIME_MIN', DEFAULT_TIME_MIN)


def time_force() -> str | None:
    return os.environ.get('TAPIFY_TIME')


def time_color() -> str:
    return os.environ.get('TAPIFY_TIME_COLOR', DEFAULT_TIME_COLOR)


def time_stack() -> bool:
    return _flag('TAPIFY_TIME_STACK', default=True)


def time_clock() -> str:
    return os.environ.get('TAPIFY_TIME_CLOCK', DEFAULT_TIME_CLOCK)


def json_lines_fail() -> bool:
    return _flag('TAPIFY_JSON_LINES_FAIL', default=False)
