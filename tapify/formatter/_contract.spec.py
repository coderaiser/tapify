import importlib

from tapify import test
from tapify.formatter.event import (
    CommentEvent,
    EndEvent,
    FailEvent,
    StartEvent,
    SuccessEvent,
    TestEndEvent,
    TestEvent,
)
from tapify.formatter.protocol import Formatter

_PACKAGES = (
    'tapify.formatters.tap',
    'tapify.formatters.short',
    'tapify.formatters.fail',
    'tapify.formatters.json_lines',
    'tapify.formatters.json_lines_fail',
    'tapify.formatters.progress_bar',
)

_HOOKS = (
    ('start', StartEvent(total=1)),
    ('test', TestEvent(test='scope: a')),
    ('test_end', TestEndEvent(count=1, total=1, test='scope: a', failed=0)),
    ('success', SuccessEvent(count=1, message='m')),
    ('fail', FailEvent(count=1, message='m', operator='ok')),
    ('comment', CommentEvent(message='m')),
    ('end', EndEvent(count=1, passed=1)),
)


def _create(package: str):
    return importlib.import_module(package).create_formatter()


def _register_protocol_case(package: str):
    @test(f'formatter contract: {package} implements the Formatter protocol')
    def _(t):
        t.ok(isinstance(_create(package), Formatter))
        t.end()


def _register_hook_case(package: str, hook: str, event):
    @test(f'formatter contract: {package} hook {hook} accepts one event')
    def _(t):
        result = getattr(_create(package), hook)(event)
        t.ok(result is None or isinstance(result, str))
        t.end()


for _package in _PACKAGES:
    _register_protocol_case(_package)
    for _hook, _event in _HOOKS:
        _register_hook_case(_package, _hook, _event)
