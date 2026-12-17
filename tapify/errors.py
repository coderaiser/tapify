"""Define the errors that tapify raises."""

_ASYNC_WITHOUT_AWAIT = "☝️ Looks like 'async' operator called without 'await'"


class AsyncWithoutAwaitError(RuntimeError):
    """Raise when a test case calls an async operator without await."""

    def __init__(self, stack: str | None = None):
        super().__init__(
            _ASYNC_WITHOUT_AWAIT if stack is None else f'{_ASYNC_WITHOUT_AWAIT}: {stack}'
        )


class MessageNotFoundError(RuntimeError):
    """Raise when the validator cannot find a message in the test cases."""

    def __init__(self, message: str):
        super().__init__(f'☝️ Looks like message cannot be found in tests: {message!r}')


class UnknownFormatterError(ValueError):
    """Raise when no formatter has the given name."""

    def __init__(self, name: str):
        super().__init__(f'Unknown formatter: {name!r}')


class NoModuleSpecError(ImportError):
    """Raise when Python cannot build a module spec for a spec file."""

    def __init__(self, path):
        super().__init__(f'Cannot load a module spec for: {path}')
