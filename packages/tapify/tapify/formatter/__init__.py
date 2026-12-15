import importlib
import importlib.metadata

from tapify.errors import UnknownFormatterError
from tapify.formatter.harness import Harness

_BUILTIN = {
    "tap": "formatter_tap",
    "fail": "formatter_fail",
    "short": "formatter_short",
    "progress-bar": "formatter_progress_bar",
    "json-lines": "formatter_json_lines",
    "json-lines-fail": "formatter_json_lines_fail",
}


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
            eps = importlib.metadata.entry_points(group="tapify.formatter")
            found = [ep for ep in eps if ep.name == name]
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
