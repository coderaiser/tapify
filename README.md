# tapify [![PyPI version][PyPIIMGURL]][PyPIURL] [![Build Status][BuildStatusIMGURL]][BuildStatusURL] [![Coverage Status][CoverageIMGURL]][CoverageURL]

[PyPIURL]: https://pypi.org/project/tapify "PyPI"
[PyPIIMGURL]: https://img.shields.io/pypi/v/tapify.svg?style=flat
[BuildStatusURL]: https://github.com/coderaiser/tapify/actions/workflows/ci.yml "Build Status"
[BuildStatusIMGURL]: https://github.com/coderaiser/tapify/actions/workflows/ci.yml/badge.svg
[CoverageURL]: https://coveralls.io/github/coderaiser/tapify?branch=master
[CoverageIMGURL]: https://coveralls.io/repos/coderaiser/tapify/badge.svg?branch=master&service=github

TAP-compatible test runner for Python, port of 📼[Supertape](https://github.com/coderaiser/supertape).

## Install

```sh
pip install tapify
```

Or add it to a project as a development dependency:

```sh
uv add --dev tapify
```

Python 3.15 or newer.

## Usage

Write a spec file:

```py
# math.spec.py
from tapify import test


@test('math: adds numbers')
def _(t):
    t.equal(1 + 1, 2)
    t.end()
```

Run it:

```sh
tapify '**/*.spec.py'
```

Exit codes follow supertape exactly:

| Code | Meaning |
|------|---------|
| `0` | all passed |
| `1` | failures |
| `2` | stopped by user |
| `3` | unhandled error |
| `4` | invalid CLI option |
| `5` | skipped tests found (`TAPIFY_CHECK_SKIPPED=1`) |

As supertape, `Ctrl+C` lets the current test end, runs one more test with the number of the last test,
prints the summary and exits with `2`. A second `Ctrl+C` changes nothing.

## Formatters

`tap`, `fail`, `short`, `progress-bar` (default), `time`, `json-lines`,
`json-lines-fail`. Select with `-f/--format`. On CI the default is `fail`.

`time` is the progress bar with a clock `⏳ mm:ss`.

`json-lines` writes one JSON object when each test case ends, the failed assertions and the
summary come at the end of the run. Like `supertape --format json-lines`.
`json-lines-fail`, or `TAPIFY_JSON_LINES_FAIL=1` with `json-lines`, writes only the failed test cases
and the summary.

A custom formatter is a module with a `create_formatter()` function. The
function returns an object that implements `tapify.formatter.protocol.Formatter`.
Each hook receives one event from `tapify.formatter.event`. A hook returns
the text to write, or `None`. Register the module in the `tapify.formatter`
entry-point group and select it with `--format name`.

## Run state

`is_only_tests()`, `is_skip_tests()` and `is_fail_tests()` tell what happened in the last run.

## call_when_tests_ends

```py
from tapify import call_when_tests_ends

call_when_tests_ends('CHECK_COVERAGE', check_coverage)
```

When the environment variable `CHECK_COVERAGE` is set, `tapify` calls `check_coverage` after the tests. A code that is not `0` or `None` becomes the exit code. `tapify` does not call it after a failed run, or when a test uses `skip` or `only`. As `callWhenTestsEnds` of [supertape](https://github.com/coderaiser/supertape).

## Environment variables

| Variable | Default | Controls |
|----------|---------|----------|
| `TAPIFY_TIMEOUT` | `3000` | per-test timeout (ms) |
| `TAPIFY_CHECK_DUPLICATES` | `1` | duplicate test-name validation |
| `TAPIFY_CHECK_SCOPES` | `1` | `scope: subject` name validation |
| `TAPIFY_CHECK_ASSERTIONS_COUNT` | `1` | one assertion per test |
| `TAPIFY_CHECK_SKIPPED` | `0` | non-zero exit on skipped tests |
| `TAPIFY_PROGRESS_BAR` | unset | force bar on (`1`) / off (`0`) |
| `TAPIFY_PROGRESS_BAR_MIN` | `100` | minimum test count that shows the bar |
| `TAPIFY_PROGRESS_BAR_COLOR` | `#f9d472` | color of the bar |
| `TAPIFY_PROGRESS_BAR_STACK` | `1` | show the stack of a failure in the bar output |
| `TAPIFY_TIME` | unset | force the `time` bar on (`1`) / off (`0`) |
| `TAPIFY_TIME_MIN` | `100` | minimum test count that shows the `time` bar |
| `TAPIFY_TIME_COLOR` | `#218bff` | color of the `time` bar |
| `TAPIFY_TIME_STACK` | `1` | show the stack of a failure in the `time` output |
| `TAPIFY_TIME_CLOCK` | `⏳` | clock sign of the `time` bar |
| `TAPIFY_JSON_LINES_FAIL` | `0` | `json-lines` writes only failures and the summary |
| `CI` | unset | truthy → fail format, bar disabled |

A sync test that runs past its timeout keeps its thread alive until the
process exits. Python cannot stop a thread, so the timeout stops reporting
the result but does not kill the thread.

## Operators

Every test receives `t`. By default a test has exactly one assertion and
ends with `t.end()`, so each snippet below is the body of its own test.

### `t.ok(value, message)` / `t.not_ok(value, message)`

Pass when the value is truthy / falsy.

```py
t.ok([1], 'list is not empty')
t.not_ok('', 'string is empty')
```

### `t.equal(result, expected, message)` / `t.not_equal(...)`

Require the same type, so `1` and `1.0` are not equal. Numbers, strings and bytes
compare by value. All other values must be the same object. Use `deep_equal`
to compare lists, dicts, tuples, sets and objects.
As `Object.is` of JavaScript, `nan` equals `nan` and `0.0` does not equal `-0.0`.

```py
t.equal(1 + 1, 2)         # pass
t.equal(1, 1.0)           # fail: int is not float
t.not_equal(1, 1.0)       # pass
```

### `t.deep_equal(result, expected, message)` / `t.not_deep_equal(...)`

Compare structures. The types must match at every level, and a failure prints
a diff.

```py
t.deep_equal({'a': [1, 2]}, {'a': [1, 2]})   # pass
t.deep_equal([1, 2], [1, 2.0])               # fail: 2 is not 2.0
t.not_deep_equal([1, 2], [1, 2.0])           # pass
```

`t.equal([1, 2], [1, 2])` fails: the two lists are different objects.

### `t.match(text, pattern, message)` / `t.not_match(...)`

Search `text` with a regular expression. `pattern` is a `str` or a compiled
`re.Pattern`. As in supertape, `^`, `(`, `)` and `[` in a `str` are literal characters.
Use a compiled pattern for anchors, groups and classes. The pattern does not have to cover the whole text. An invalid
pattern fails the assertion.

```py
t.match('tapify 0.1.1', r'\d+\.\d+')
t.match('Hello', re.compile('hello', re.I))
t.not_match('tapify', r'\d')
```

### `t.pass_(message)` / `t.fail(message)`

Pass or fail without a condition. `pass` is a Python keyword, so the
operator is named `pass_`.

```py
t.pass_('reached')
t.fail('not implemented')
```

`t.fail` also accepts an exception. The report then shows its traceback.

```py
try:
    run()
except ValueError as e:
    t.fail(e)
```

### `t.comment(message)`

Print a line to the report. It is not an assertion and does not count
toward the one-assertion limit.

```py
t.comment('slow path')
t.ok(True)
```

### `t.end()`

Finish the test. It is not an assertion. Calling it twice, or running an
assertion after it, fails the test.

### Stubs

`stub()` is a mock function, as in
[supertape](https://github.com/coderaiser/supertape). `test.stub` is the same
function.

```py
from tapify import stub, test


@test('load: reads the file once')
def _(t):
    read = stub().returns('text')
    load(read)

    t.called_with(read, ['config.toml'])
    t.end()
```

| Stub | Meaning |
|---|---|
| `stub(impl)` | call `impl`, record the call |
| `.called_with(*args, **kwargs)` | `True` when the last call matches, else print a diff |
| `.returns(value)` | return `value` |
| `.throws(error)` | raise `error` |
| `.resolves(value)`, `.rejects(error)` | the same for `await` |
| `.with_name(name)` | set the name, the order operators need it |
| `.args`, `.kwargs` | one item for each call |
| `.called`, `.call_count` | was it called, how many times |

| Operator | Passes when |
|---|---|
| `t.called_with(fn, args, kwargs={})` | the last call had these arguments |
| `t.called_with_no_args(fn)` | the last call had no arguments |
| `t.not_called(fn)` | there was no call |
| `t.called_once(fn)`, `t.called_twice(fn)` | there were one or two calls |
| `t.called_count(fn, count)` | there were `count` calls |
| `t.called_before(fn1, fn2)`, `t.called_after(fn1, fn2)` | the order is right |
| `t.called_in_order([fn1, fn2])` | the order is right for the list |

### `strip_equal` / `strip_end_equal`

Compare text without colors and empty lines. `strip_equal` also removes the
indents, `strip_end_equal` removes only the spaces at the end of each line.

```py
from tapify import test
from tapify.operator_strip import strip_end_equal, strip_equal

ext = test.extend({'strip_equal': strip_equal, 'strip_end_equal': strip_end_equal})
```

### Custom operators

`test.extend` returns a new `test` function with extra operators. Each
operator is built from a factory that receives the built-in operators and
returns the function to call. Return the result of a built-in operator to
get its report for free. An operator can be `async`, then call it with `await`.
An operator that returns no result fails.

```py
from tapify import test

ext = test.extend({
    'pos': lambda ops: lambda x: ops['ok'](x > 0, 'should be positive'),
})


@ext('math: positive')
def _(t):
    t.pos(5)
    t.end()
```

## Development

Install the dependencies with `uv sync`.

Run every task with [Poe the Poet](https://poethepoet.natn.io): `uv run poe <task>`.

| Task | Action |
|------|--------|
| `poe test` | run all specs once |
| `poe test:no-worker` | run all specs in the main process |
| `poe coverage` | run specs with coverage, fail below 100% |
| `poe types` | check types for the project and the public API |
| `poe lint` | check style and errors, change no file |
| `poe fix:lint` | fix errors, format the code |
| `poe patch` | check, then release a patch version |
| `poe minor` | check, then release a minor version |
| `poe major` | check, then release a major version |

A release task is run by [wisdom](https://github.com/coderaiser/wisdom): it runs the checks
(the `wisdom` task), bumps the version in `pyproject.toml`, updates `ChangeLog`,
runs `uv lock && uv build` (the `wisdom:build` task), commits, tags `vMAJOR.MINOR.PATCH`,
pushes and creates the GitHub Release. The tag starts the `Release` workflow, which publishes
to PyPI ([Trusted Publishing](https://docs.pypi.org/trusted-publishers/)).

Commit messages use `<type>: <scope>: <message>`. Types: `feature`, `fix`,
`performance`, `refactor`, `documentation`, `test`, `chore`.

# License

MIT
