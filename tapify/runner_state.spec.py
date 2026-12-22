from tapify import test
from tapify.runner_state import Counts, RunnerState


class _Sink:
    def emit(self, event, data=None, **kwargs):
        pass


@test('runner_state: counts start at zero')
def _(t):
    counts = Counts()
    expected = (0, 0, 0)
    t.deep_equal((counts.count, counts.failed, counts.passed), expected)
    t.end()


@test('runner_state: inc_count adds one')
def _(t):
    counts = Counts()
    counts.inc_count()
    result = counts.count
    t.equal(result, 1)
    t.end()


@test('runner_state: inc_failed adds one')
def _(t):
    counts = Counts()
    counts.inc_failed()
    result = counts.failed
    t.equal(result, 1)
    t.end()


@test('runner_state: inc_passed adds one')
def _(t):
    counts = Counts()
    counts.inc_passed()
    result = counts.passed
    t.equal(result, 1)
    t.end()


@test('runner_state: a new state is open, not ended and has no assertions')
def _(t):
    state = RunnerState(formatter=_Sink())
    expected = (0, False, False)
    t.deep_equal((state.assertions_count, state.is_ended, state.closed), expected)
    t.end()


@test('runner_state: a new state starts with its own counts')
def _(t):
    first = RunnerState(formatter=_Sink())
    second = RunnerState(formatter=_Sink())
    first.counts.inc_count()
    result = second.counts.count
    t.equal(result, 0)
    t.end()


@test('runner_state: the state keeps the formatter')
def _(t):
    formatter = _Sink()
    t.ok(RunnerState(formatter=formatter).formatter is formatter)
    t.end()
