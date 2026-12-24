from tapify._version import read_version
from tapify.runner_state import is_fail_tests, is_only_tests, is_skip_tests
from tapify.stub import stub
from tapify.supertape import (
    call_when_tests_ends,
    create_stream,
    create_test,
    init,
    run,
    test,
)

__version__ = read_version('tapify')

__all__ = [
    '__version__',
    'call_when_tests_ends',
    'create_stream',
    'create_test',
    'init',
    'is_fail_tests',
    'is_only_tests',
    'is_skip_tests',
    'run',
    'stub',
    'test',
]
