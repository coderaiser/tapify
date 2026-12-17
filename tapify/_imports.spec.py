import ast
from pathlib import Path

from tapify import test

_ROOT = Path(__file__).parent
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
_ALLOWED = {'colorama'}


def _module_name(node: ast.Import | ast.ImportFrom) -> str:
    if isinstance(node, ast.ImportFrom):
        return node.module or ''
    return node.names[0].name


def _find_local_imports(tree: ast.AST) -> list[int]:
    found: list[int] = []

    def visit(node: ast.AST, is_nested: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if (
                is_nested
                and isinstance(child, (ast.Import, ast.ImportFrom))
                and _module_name(child).split('.')[0] not in _ALLOWED
            ):
                found.append(child.lineno)
            visit(child, is_nested or isinstance(child, _SCOPES))

    visit(tree, False)
    return found


def _source_files() -> list[Path]:
    return sorted(p for p in _ROOT.rglob('*.py') if not p.name.endswith('.spec.py'))


@test('imports: no import statement inside a function or class body')
def _(t):
    result = {}
    for path in _source_files():
        lines = _find_local_imports(ast.parse(path.read_text(encoding='utf-8')))
        if lines:
            result[path.relative_to(_ROOT).as_posix()] = lines
    expected = {}
    t.deep_equal(result, expected)
    t.end()


@test('imports: finder reports an import inside a function')
def _(t):
    tree = ast.parse('def f():\n    import os\n')
    result = _find_local_imports(tree)
    expected = [2]
    t.deep_equal(result, expected)
    t.end()


@test('imports: finder reports an import inside a class')
def _(t):
    tree = ast.parse('class A:\n    from os import path\n')
    result = _find_local_imports(tree)
    expected = [2]
    t.deep_equal(result, expected)
    t.end()


@test('imports: finder ignores a module-level import')
def _(t):
    tree = ast.parse('import os\nfrom sys import path\n')
    result = _find_local_imports(tree)
    expected = []
    t.deep_equal(result, expected)
    t.end()


@test('imports: finder ignores the colorama import')
def _(t):
    tree = ast.parse('def f():\n    import colorama\n')
    result = _find_local_imports(tree)
    expected = []
    t.deep_equal(result, expected)
    t.end()
