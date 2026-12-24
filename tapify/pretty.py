import dataclasses
import pprint

_BRACKETS = {list: ('[', ']'), tuple: ('(', ')'), set: ('{', '}'), frozenset: ('frozenset({', '})')}
_STEP = '  '


def pretty(value) -> str:
    return '\n'.join(_lines(value, set()))


def _sorted(items) -> list:
    try:
        return sorted(items)
    except TypeError:
        return sorted(items, key=repr)


def _parts(value) -> tuple[str, str, list] | None:
    kind = type(value)
    if kind is dict:
        return '{', '}', [(f'{key!r}: ', value[key]) for key in _sorted(value)]
    if kind in (set, frozenset):
        return *_BRACKETS[kind], [('', item) for item in _sorted(value)]
    if kind in (list, tuple):
        return *_BRACKETS[kind], [('', item) for item in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        names = [field.name for field in dataclasses.fields(value) if field.repr]
        return f'{kind.__name__}(', ')', [(f'{name}=', getattr(value, name)) for name in names]
    return None


def _lines(value, seen: set) -> list[str]:
    if type(value) in (str, bytes):
        return [repr(line) for line in value.splitlines(keepends=True)] or [repr(value)]
    parts = _parts(value)
    if parts is None or not parts[2] or id(value) in seen:
        return pprint.pformat(value).splitlines()
    start, stop, items = parts
    seen.add(id(value))
    lines = [start]
    for label, item in items:
        first, *rest = _lines(item, seen)
        body = [f'{label}{first}', *rest]
        body[-1] += ','
        lines += [_STEP + line for line in body]
    seen.remove(id(value))
    return [*lines, stop]
