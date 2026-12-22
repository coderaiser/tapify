import os
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from tapify import config, test

_PACKAGE = Path(__file__).parent

_CASES = (
    ('timeout', config.timeout, 'TAPIFY_TIMEOUT', '10', 10, 3000),
    ('check_skipped', config.check_skipped, 'TAPIFY_CHECK_SKIPPED', '1', True, False),
    ('check_duplicates', config.check_duplicates, 'TAPIFY_CHECK_DUPLICATES', '0', False, True),
    ('check_scopes', config.check_scopes, 'TAPIFY_CHECK_SCOPES', '0', False, True),
    (
        'check_assertions_count',
        config.check_assertions_count,
        'TAPIFY_CHECK_ASSERTIONS_COUNT',
        '0',
        False,
        True,
    ),
    ('is_ci', config.is_ci, 'CI', '1', True, False),
    ('progress_bar_min', config.progress_bar_min, 'TAPIFY_PROGRESS_BAR_MIN', '5', 5, 100),
    ('progress_bar_force', config.progress_bar_force, 'TAPIFY_PROGRESS_BAR', '1', '1', None),
    (
        'terminal_emulator',
        config.terminal_emulator,
        'TERMINAL_EMULATOR',
        'JetBrains',
        'JetBrains',
        '',
    ),
    (
        'progress_bar_color',
        config.progress_bar_color,
        'TAPIFY_PROGRESS_BAR_COLOR',
        'red',
        'red',
        '#f9d472',
    ),
    (
        'progress_bar_stack',
        config.progress_bar_stack,
        'TAPIFY_PROGRESS_BAR_STACK',
        '0',
        False,
        True,
    ),
)


@contextmanager
def _env(name, value):
    with mock.patch.dict(os.environ):
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
        yield


def _register_set_case(name, accessor, variable, text, expected):
    @test(f'config: {name} parses the value of {variable}')
    def _(t):
        with _env(variable, text):
            result = accessor()
            t.equal(result, expected)
            t.end()


def _register_default_case(name, accessor, variable, default):
    @test(f'config: {name} returns the default when {variable} is absent')
    def _(t):
        with _env(variable, None):
            result = accessor()
            t.equal(result, default)
            t.end()


for _name, _accessor, _variable, _text, _value, _default in _CASES:
    _register_set_case(_name, _accessor, _variable, _text, _value)
    _register_default_case(_name, _accessor, _variable, _default)


@test('config: timeout returns an int when the variable is set')
def _(t):
    with _env('TAPIFY_TIMEOUT', '10'):
        result = type(config.timeout())
        t.equal(result, int)
        t.end()


@test('config: timeout returns an int when the variable is absent')
def _(t):
    with _env('TAPIFY_TIMEOUT', None):
        result = type(config.timeout())
        t.equal(result, int)
        t.end()


@test('config: is_ci is false when CI is an empty text')
def _(t):
    with _env('CI', ''):
        t.not_ok(config.is_ci())
        t.end()


def _direct_readers() -> list[str]:
    found: list[str] = []
    for path in sorted(_PACKAGE.rglob('*.py')):
        if path.name.endswith('.spec.py') or path.name == 'config.py':
            continue
        text = path.read_text(encoding='utf-8')
        if 'os.environ' in text or 'os.getenv' in text:
            found.append(path.relative_to(_PACKAGE).as_posix())
    return found


@test('config: no module outside config.py reads the environment')
def _(t):
    result = _direct_readers()
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('config: is_set')
def _(t):
    with mock.patch.dict(os.environ, {'HOOK': '1'}):
        result = config.is_set('HOOK')

    t.ok(result)
    t.end()


@test('config: is_set: empty')
def _(t):
    with mock.patch.dict(os.environ, {'HOOK': ''}):
        result = config.is_set('HOOK')

    t.not_ok(result)
    t.end()
