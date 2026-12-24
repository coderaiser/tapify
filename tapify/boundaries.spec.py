from pathlib import Path

from splin import splin
from splin.plugins import boundaries

from tapify import test

_ROOT = Path(__file__).parent
_TIMEOUT_MS = 10_000

_ALLOWED: dict[str, set[str]] = {
    '': {'_version', 'runner_state', 'stub', 'supertape'},
    '__main__': {'', 'cli', 'errors', 'exit_codes', 'stop', 'supertape', 'validator', 'worker'},
    'cli': {'config', 'exit_codes', 'formatter'},
    'config': set(),
    'diff': {'format', 'pretty'},
    'errors': set(),
    'exit_codes': set(),
    'format': set(),
    'formatter': {'errors'},
    'formatters': {'config', 'formatter'},
    'is_debug': set(),
    'operator_strip': set(),
    'operator_stub': {'operators', 'stub'},
    'operators': {'diff', 'format', 'operator_stub', 'runner_state', 'stack'},
    'pretty': set(),
    'run_tests': {'config', 'formatter', 'is_debug', 'operators', 'runner_state', 'validator'},
    'runner_state': {'formatter'},
    'stack': set(),
    'stop': set(),
    'stub': {'operators'},
    'supertape': {'config', 'formatter', 'run_tests', 'stack', 'stub', 'test_case'},
    'test_case': set(),
    'validator': {'errors', 'test_case'},
    '_version': set(),
    'worker': {'config', 'exit_codes', 'formatter', 'run_tests', 'stop'},
}

_OPTIONS = {
    'package': 'tapify',
    'allowed': _ALLOWED,
    'external': {
        'colorama': ['__main__'],
        'deepdiff': ['operators'],
        'typing_extensions': ['formatters'],
    },
    'public': {
        'cli': ['parse_args'],
        'formatter': ['event', 'protocol'],
    },
}


def _layer(path: Path) -> str:
    parts = path.relative_to(_ROOT).parts
    return parts[0].removesuffix('.py') if len(parts) > 1 or path.name != '__init__.py' else ''


def _source_files() -> list[Path]:
    return sorted(p for p in _ROOT.rglob('*.py') if not p.name.endswith('.spec.py'))


def _places(path: Path) -> list[str]:
    rules = {boundaries.name: ['on', {**_OPTIONS, 'layer': _layer(path)}]}
    _, places = splin(path.read_text(encoding='utf-8'), plugins=[boundaries], rules=rules)
    name = path.relative_to(_ROOT)
    return [f'{name}:{place.position.line}: {place.message}' for place in places]


@test('boundaries: every import follows the table of layers', timeout=_TIMEOUT_MS)
def _(t):
    result = [*_places(path) for path in _source_files()]
    expected = []
    t.deep_equal(result, expected)
    t.end()
