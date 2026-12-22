from dataclasses import dataclass, field
from typing import Any, TypedDict
lazy from collections.abc import Callable


class Validations(TypedDict, total=False):
    """Name the checks that the validator can run."""

    check_duplicates: bool
    check_scopes: bool
    check_assertions_count: bool


def default_validations() -> Validations:
    return {
        'check_duplicates': True,
        'check_scopes': True,
        'check_assertions_count': True,
    }


@dataclass(slots=True)
class TestCase:
    message: str
    fn: Callable[..., Any]
    skip: bool = False
    only: bool = False
    extensions: dict = field(default_factory=dict)
    at: str = ''
    validations: Validations = field(default_factory=default_validations)
    timeout: int | None = None
