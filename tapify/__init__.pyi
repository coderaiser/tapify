"""The public, type-checked surface of tapify.

This file is the contract external users type-check their own tests against.
The engine behind it (tapify/*.py) is free to stay loosely
typed; only what is declared here is promised to stay stable and typed.
"""

from collections.abc import Callable
from io import StringIO
from typing import Concatenate, ParamSpec, Protocol, TextIO, TypedDict, TypeVar, overload

__version__: str

P = ParamSpec('P')
R = TypeVar('R')
TestFunction = TypeVar('TestFunction', bound=Callable[..., object])

class Tap(Protocol):
    """What a test function receives as `t`. Call these to make assertions."""

    def ok(self, result: object, message: str = ...) -> None: ...
    def not_ok(self, result: object, message: str = ...) -> None: ...
    def equal(self, result: object, expected: object, message: str = ...) -> None: ...
    def not_equal(self, result: object, expected: object, message: str = ...) -> None: ...
    def deep_equal(self, result: object, expected: object, message: str = ...) -> None: ...
    def not_deep_equal(self, result: object, expected: object, message: str = ...) -> None: ...
    def pass_(self, message: str = ...) -> None: ...
    def fail(self, error: str | BaseException, at: str = ...) -> None: ...
    def match(self, result: str, pattern: str, message: str = ...) -> None: ...
    def not_match(self, result: str, pattern: str, message: str = ...) -> None: ...
    def end(self) -> None: ...
    def comment(self, message: str) -> None: ...

class _TestFn:
    @overload
    def __call__(
        self, message: str, fn: Callable[Concatenate[Tap, P], R], **options: object
    ) -> Callable[Concatenate[Tap, P], R]: ...
    @overload
    def __call__(
        self, message: str, fn: None = None, **options: object
    ) -> Callable[[Callable[Concatenate[Tap, P], R]], Callable[Concatenate[Tap, P], R]]: ...
    @overload
    def only(
        self, message: str, fn: Callable[Concatenate[Tap, P], R], **options: object
    ) -> Callable[Concatenate[Tap, P], R]: ...
    @overload
    def only(
        self, message: str, fn: None = None, **options: object
    ) -> Callable[[Callable[Concatenate[Tap, P], R]], Callable[Concatenate[Tap, P], R]]: ...
    @overload
    def skip(
        self, message: str, fn: Callable[Concatenate[Tap, P], R], **options: object
    ) -> Callable[Concatenate[Tap, P], R]: ...
    @overload
    def skip(
        self, message: str, fn: None = None, **options: object
    ) -> Callable[[Callable[Concatenate[Tap, P], R]], Callable[Concatenate[Tap, P], R]]: ...
    def extend(self, extensions: dict[str, Callable[..., object]]) -> _TestFn: ...

test: _TestFn

def stub(
    overrides: dict[str, Callable[..., object]],
) -> Callable[[Callable[Concatenate[Tap, P], R]], Callable[Concatenate[Tap, P], R]]: ...

class Options(TypedDict, total=False):
    format: str
    run: bool
    quiet: bool
    stream: TextIO
    check_duplicates: bool
    check_scopes: bool
    check_assertions_count: bool

def call_when_tests_ends(name: str, fn: Callable[[], int | None]) -> None: ...
def init(options: Options) -> None: ...
def run() -> dict[str, object]: ...
def create_stream() -> object: ...
@overload
def create_test(
    *, test_format: str = ..., formatter: object = ..., stream: None = None
) -> tuple[_TestFn, StringIO, Callable[[], None]]: ...
@overload
def create_test(
    *, test_format: str = ..., formatter: object = ..., stream: TextIO
) -> tuple[_TestFn, TextIO, Callable[[], None]]: ...
