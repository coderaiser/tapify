# tapify [![Build Status][BuildStatusIMGURL]][BuildStatusURL] [![Coverage Status][CoverageIMGURL]][CoverageURL]

[BuildStatusURL]: https://github.com/coderaiser/tapify/actions/workflows/ci.yml "Build Status"
[BuildStatusIMGURL]: https://github.com/coderaiser/tapify/actions/workflows/ci.yml/badge.svg
[CoverageURL]: https://coveralls.io/github/coderaiser/tapify?branch=master
[CoverageIMGURL]: https://coveralls.io/repos/coderaiser/tapify/badge.svg?branch=master&service=github

TAP-compatible test runner for Python — a faithful port of
[supertape](https://github.com/coderaiser/supertape).

## Install

```sh
uv sync
```

## Development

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

A release task runs the checks, then bumps the version in all packages,
updates `CHANGELOG.md`, builds, commits, tags `vMAJOR.MINOR.PATCH`, and pushes.
The tag starts the `Release` workflow. The workflow publishes to PyPI
([Trusted Publishing](https://docs.pypi.org/trusted-publishers/)) and creates
the GitHub Release from the changelog entry.

Commit messages use `<type>: <scope>: <message>`. Types: `feature`, `fix`,
`performance`, `refactor`, `documentation`, `test`, `chore`.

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
tapify 'packages/**/*.spec.py'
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

## Formatters

`tap`, `fail`, `short`, `progress-bar` (default), `json-lines`. Select with
`-f/--format`. On CI the default is `tap`.

A custom formatter is a module with a `create_formatter()` function. The
function returns an object that implements `tapify.formatter.protocol.Formatter`.
Each hook receives one event from `tapify.formatter.event`. A hook returns
the text to write, or `None`. Register the module in the `tapify.formatter`
entry-point group.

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
| `CI` | unset | truthy → tap format, bar disabled |

A sync test that runs past its timeout keeps its thread alive until the
process exits. Python cannot stop a thread, so the timeout stops reporting
the result but does not kill the thread.

## Operators

`t.ok`, `t.not_ok`, `t.equal`, `t.not_equal`, `t.deep_equal`,
`t.not_deep_equal`, `t.pass_`, `t.fail`, `t.match`, `t.not_match`,
`t.comment`, `t.end`. Extend with `test.extend({...})`.

## Development

Lint and format with ruff, run the self-hosting suite, check coverage and types:

```sh
uv run ruff check . && uv run ruff format --check .
uv run python -m tapify 'packages/**/*.spec.py' -f tap --no-worker
uv run coverage run -m tapify 'packages/**/*.spec.py' -f tap --no-worker
uv run coverage report --fail-under=100
uv run ty check --exit-zero-on-warning
```
The test runner is the project itself: the spec files above are executed by
`tapify`.
