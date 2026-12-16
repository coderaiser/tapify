from tapify import test
from tapify.errors import (
    AsyncWithoutAwaitError,
    MessageNotFoundError,
    NoModuleSpecError,
    UnknownFormatterError,
)


@test("errors: AsyncWithoutAwaitError has the default message")
def _(t):
    t.equal(str(AsyncWithoutAwaitError()), "☝️ Looks like 'async' operator called without 'await'")
    t.end()


@test("errors: AsyncWithoutAwaitError appends the stack to the message")
def _(t):
    t.equal(
        str(AsyncWithoutAwaitError("stack")),
        "☝️ Looks like 'async' operator called without 'await': stack",
    )
    t.end()


@test("errors: AsyncWithoutAwaitError is a RuntimeError")
def _(t):
    t.ok(isinstance(AsyncWithoutAwaitError(), RuntimeError))
    t.end()


@test("errors: MessageNotFoundError names the message")
def _(t):
    t.equal(
        str(MessageNotFoundError("scope: a")),
        "☝️ Looks like message cannot be found in tests: 'scope: a'",
    )
    t.end()


@test("errors: MessageNotFoundError is a RuntimeError")
def _(t):
    t.ok(isinstance(MessageNotFoundError("a"), RuntimeError))
    t.end()


@test("errors: UnknownFormatterError names the formatter")
def _(t):
    t.equal(str(UnknownFormatterError("x")), "Unknown formatter: 'x'")
    t.end()


@test("errors: UnknownFormatterError is a ValueError")
def _(t):
    t.ok(isinstance(UnknownFormatterError("x"), ValueError))
    t.end()


@test("errors: NoModuleSpecError names the path")
def _(t):
    t.equal(str(NoModuleSpecError("a.py")), "Cannot load a module spec for: a.py")
    t.end()


@test("errors: NoModuleSpecError is an ImportError")
def _(t):
    t.ok(isinstance(NoModuleSpecError("a.py"), ImportError))
    t.end()
