import re
import traceback
from pathlib import Path
from unittest import mock

from tapify import test
from tapify.stack import _PACKAGE_DIR, _is_user, filter_frames, get_at, get_stack, is_internal


@test('stack: get_at returns user frame')
def _(t):
    at = get_at()
    t.match(at, r'\.py:\d+$')
    t.end()


@test('stack: filter_frames keeps deepest user frame onward')
def _(t):
    frames = traceback.extract_stack()
    kept = filter_frames(frames)
    t.not_equal(kept, frames)
    t.end()


@test('stack: filter_frames drops python internals from head')
def _(t):
    kept = filter_frames(traceback.extract_stack())
    names = [frame.filename for frame in kept]
    t.ok(not is_internal(names[0]) or len(kept) == 1)
    t.end()


@test('stack: get_stack output has no runpy/threading frames')
def _(t):
    stack = get_stack()
    t.ok('runpy' not in stack and 'threading' not in stack)
    t.end()


@test('stack: get_stack starts at a user file')
def _(t):
    stack = get_stack()
    first_file = next(line for line in stack.splitlines() if 'File "' in line)
    t.match(first_file, rf'{re.escape(Path(__file__.removesuffix(".spec.py")).name)}')
    t.end()


@test('stack: get_at falls back when no user frame exists')
def _(t):
    frames = [
        mock.Mock(filename='/usr/lib/python3.12/threading.py', lineno=1030),
        mock.Mock(filename='<frozen runpy>', lineno=198),
    ]
    with mock.patch('tapify.stack.traceback.extract_stack', return_value=frames):
        at = get_at()
    expected = 'at <frozen runpy>:198'
    t.equal(at, expected)
    t.end()


@test('stack: get_at skips site-packages and falls back')
def _(t):
    frames = [
        mock.Mock(filename='/env/site-packages/x.py', lineno=1),
        mock.Mock(filename='user.py', lineno=42),
    ]
    with mock.patch('tapify.stack.traceback.extract_stack', return_value=frames):
        at = get_at()
    expected = 'at user.py:42'
    t.equal(at, expected)
    t.end()


@test('stack: get_at skips frozen frames')
def _(t):
    frames = [
        mock.Mock(filename='<frozen importlib._bootstrap>', lineno=488),
        mock.Mock(filename='user.py', lineno=42),
    ]
    with mock.patch('tapify.stack.traceback.extract_stack', return_value=frames):
        at = get_at()
    expected = 'at user.py:42'
    t.equal(at, expected)
    t.end()


@test('stack: get_at skips threading internals')
def _(t):
    frames = [
        mock.Mock(filename='/usr/lib/python3.12/threading.py', lineno=1030),
        mock.Mock(
            filename='/usr/lib/python3.12/concurrent/futures/thread.py',
            lineno=92,
        ),
        mock.Mock(filename='user.py', lineno=42),
    ]
    with mock.patch('tapify.stack.traceback.extract_stack', return_value=frames):
        at = get_at()
    expected = 'at user.py:42'
    t.equal(at, expected)
    t.end()


@test('stack: get_at falls back when only tapify frames')
def _(t):
    only_tapify = [mock.Mock(filename='x/tapify/y.py', lineno=7)]
    with mock.patch('tapify.stack.traceback.extract_stack', return_value=only_tapify):
        at = get_at()
    t.match(at, r'at x/tapify/y\.py:7$')
    t.end()


@test('stack: _is_user rejects internal and generated filenames')
def _(t):
    result = (
        _is_user('<frozen runpy>'),
        _is_user('/x/asyncio/base.py'),
        _is_user(f'{_PACKAGE_DIR}operators.py'),
        _is_user('/env/site-packages/pkg/mod.py'),
        _is_user(f'{_PACKAGE_DIR}formatters/tap/__init__.py'),
        _is_user('/tmp/user_code.spec.py'),
    )
    expected = (False, False, False, False, False, True)
    t.deep_equal(result, expected)
    t.end()


@test('stack: _is_user handles windows path separators')
def _(t):
    result = (
        _is_user(f'{_PACKAGE_DIR}run_tests.py'.replace('/', '\\')),
        _is_user(r'C:\Python312\Lib\asyncio\base_events.py'),
        _is_user(f'{_PACKAGE_DIR}stack.spec.py'.replace('/', '\\')),
    )
    expected = (False, False, True)
    t.deep_equal(result, expected)
    t.end()


@test('stack: is_internal detects python internals on both path separators')
def _(t):
    result = (
        is_internal('/usr/lib/python3.12/threading.py'),
        is_internal(r'C:\Python312\Lib\asyncio\base_events.py'),
        is_internal('/tmp/user_code.py'),
    )
    expected = (True, True, False)
    t.deep_equal(result, expected)
    t.end()
