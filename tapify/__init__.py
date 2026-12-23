from tapify._version import read_version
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
    'run',
    'stub',
    'test',
]
