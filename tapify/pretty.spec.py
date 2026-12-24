from dataclasses import dataclass

from tapify import test
from tapify.pretty import pretty


@dataclass
class _Point:
    x: int
    items: list


@test('pretty: nested containers have one item on each line')
def _(t):
    result = pretty({'b': (1,), 'a': {2, 1}})
    expected = "{\n  'a': {\n    1,\n    2,\n  },\n  'b': (\n    1,\n  ),\n}"
    t.equal(result, expected)
    t.end()


@test('pretty: a dataclass is expanded')
def _(t):
    result = pretty(_Point(1, []))
    expected = '_Point(\n  x=1,\n  items=[],\n)'
    t.equal(result, expected)
    t.end()


@test('pretty: a text has one line for each line')
def _(t):
    result = pretty('a\nb')
    expected = "'a\\n'\n'b'"
    t.equal(result, expected)
    t.end()


@test('pretty: an empty text stays visible')
def _(t):
    result = pretty('')
    expected = "''"
    t.equal(result, expected)
    t.end()


@test('pretty: keys that do not compare are sorted by repr')
def _(t):
    result = pretty({1: 1, 'a': 2})
    expected = "{\n  'a': 2,\n  1: 1,\n}"
    t.equal(result, expected)
    t.end()


@test('pretty: a list that contains itself ends')
def _(t):
    value = []
    value.append(value)
    t.match(pretty(value), 'Recursion')
    t.end()
