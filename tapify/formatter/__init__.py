import importlib
import importlib.metadata

from tapify.errors import UnknownFormatterError
from tapify.formatter.harness import Harness

_BUILTIN = {
    'tap': 'tapify.formatters.tap',
    'fail': 'tapify.formatters.fail',
    'short': 'tapify.formatters.short',
    'progress-bar': 'tapify.formatters.progress_bar',
    'time': 'tapify.formatters.time',
    'json-lines': 'tapify.formatters.json_lines',
    'json-lines-fail': 'tapify.formatters.json_lines_fail',
}


def find_entry_points(name: str) -> list:
    eps = importlib.metadata.entry_points(group='tapify.formatter')
    return [ep for ep in eps if ep.name == name]


def create_formatter(name):
    """Return (harness, facade). The facade has .emit(event, data).

    The name is a string or a module object.
    A string is a built-in name or an entry-point name.
    """
    if isinstance(name, str):
        pkg = _BUILTIN.get(name)
        if pkg:
            module = importlib.import_module(pkg)
        else:
            found = find_entry_points(name)
            if not found:
                raise UnknownFormatterError(name)
            module = found[0].load()
    else:
        module = name

    harness = Harness(module)

    class _Facade:
        def emit(self, event: str, data: dict[str, object] | None = None, **kwargs: object) -> None:
            harness.write(event, data or kwargs)

    return harness, _Facade()
