import asyncio
import os
import time
import typing
from collections.abc import Callable
from dataclasses import fields
from unittest import mock

from tapify import supertape, test
from tapify.run_tests import run_tests
from tapify.test_case import TestCase, Validations, default_validations


def _pass(t):
    t.ok(True)
    t.end()


def _slow(t):
    time.sleep(0.05)
    t.ok(True)
    t.end()


def _run(cases):
    class Fmt:
        def emit(self, event, data=None, **kw):
            pass

    return asyncio.run(run_tests(cases, formatter=Fmt()))


@test('test_case: has the eight fields in the documented order')
def _(t):
    names = tuple(field.name for field in fields(TestCase))
    expected = ('message', 'fn', 'skip', 'only', 'extensions', 'at', 'validations', 'timeout')
    t.deep_equal(names, expected)
    t.end()


@test('test_case: fields have the documented types')
def _(t):
    hints = typing.get_type_hints(TestCase)
    expected = {
        'message': str,
        'fn': Callable[..., typing.Any],
        'skip': bool,
        'only': bool,
        'extensions': dict,
        'at': str,
        'validations': Validations,
        'timeout': int | None,
    }
    t.deep_equal(hints, expected)
    t.end()


@test('test_case: required fields only fill the optional fields with defaults')
def _(t):
    case = TestCase(message='scope: min', fn=_pass)
    result = (
        case.skip,
        case.only,
        case.extensions,
        case.at,
        case.validations,
        case.timeout,
    )
    expected = (False, False, {}, '', default_validations(), None)
    t.deep_equal(result, expected)
    t.end()


@test('test_case: default_validations enables every check')
def _(t):
    result = default_validations()
    expected = {'check_duplicates': True, 'check_scopes': True, 'check_assertions_count': True}
    t.deep_equal(result, expected)
    t.end()


@test('test_case: two test cases do not share mutable defaults')
def _(t):
    first = TestCase(message='scope: a', fn=_pass)
    second = TestCase(message='scope: b', fn=_pass)
    first.extensions['x'] = 1
    first.validations['check_scopes'] = False
    expected = ({}, default_validations())
    t.deep_equal((second.extensions, second.validations), expected)
    t.end()


@test('test_case: run_tests runs a test case that has only the required fields')
def _(t):
    result = _run([TestCase(message='scope: min', fn=_pass)])
    expected = (1, 0)
    t.deep_equal((result['passed'], result['failed']), expected)
    t.end()


@test('test_case: run_tests counts a skipped test case')
def _(t):
    result = _run([TestCase(message='scope: skipped', fn=_pass, skip=True)])
    expected = (0, 1)
    t.deep_equal((result['count'], result['skipped']), expected)
    t.end()


@test('test_case: run_tests runs only the test case marked only')
def _(t):
    cases = [
        TestCase(message='scope: other', fn=_pass),
        TestCase(message='scope: chosen', fn=_pass, only=True),
    ]
    result = _run(cases)
    expected = (1, 1)
    t.deep_equal((result['passed'], result['skipped']), expected)
    t.end()


@test('test_case: run_tests reads the timeout from the environment when it is None')
def _(t):
    with mock.patch.dict(os.environ, {'TAPIFY_TIMEOUT': '10'}):
        result = _run([TestCase(message='scope: slow', fn=_slow)])
    t.equal(result['failed'], 1)
    t.end()


@test('test_case: test registers a test case with the documented defaults')
def _(t):
    supertape.reset()
    with mock.patch.dict(os.environ):
        os.environ.pop('TAPIFY_TIMEOUT', None)
        supertape.test('scope: registered', _pass)
    entry = supertape.get_tests()[-1]
    result = (
        isinstance(entry, TestCase),
        entry.message,
        entry.skip,
        entry.only,
        entry.extensions,
        entry.validations,
        entry.timeout,
    )
    supertape.reset()
    expected = (True, 'scope: registered', False, False, {}, default_validations(), 3000)
    t.deep_equal(result, expected)
    t.end()


@test('test_case: default_validations has every key of Validations')
def _(t):
    result = set(default_validations())
    t.deep_equal(result, set(Validations.__annotations__))
    t.end()
