import re
from dataclasses import dataclass, field

from tapify.errors import MessageNotFoundError

_DUPLICATE_COUNT = 2
_SCOPE_RE = re.compile(r"^[\w\-/\d\s]+:.*")

_VALIDATIONS_DEFAULTS: dict = {
    "check_duplicates": True,
    "check_scopes": True,
    "check_assertions_count": True,
}


@dataclass(slots=True)
class ValidatorState:
    processed: set[str] = field(default_factory=set)
    validations: dict = field(default_factory=lambda: dict(_VALIDATIONS_DEFAULTS))


_default_state = ValidatorState()


def set_validations(v: dict, *, state: ValidatorState = _default_state):
    """Update the validations. The CLI calls it after it parses the arguments."""
    state.validations.update(v)


def reset_validations(*, state: ValidatorState = _default_state):
    """Restore the default validations of one state. Spec files use it between test cases."""
    state.validations.clear()
    state.validations.update(_VALIDATIONS_DEFAULTS)


def create_validator(*, tests: list, state: ValidatorState = _default_state):
    """Return validate(msg, *, assertions_count). It returns [message, at] or an empty list."""

    def validate(msg: str, *, assertions_count: int) -> list:
        if not any(state.validations.values()):
            return []
        entries = [t for t in tests if t.message == msg]
        if not entries:
            raise MessageNotFoundError(msg)
        for name, enabled in state.validations.items():
            if not enabled:
                continue
            result = _VALIDATORS[name](msg, entries, assertions_count, state)
            if result:
                return result
        return []

    return validate


def reset_processed(*, state: ValidatorState = _default_state) -> None:
    """Clear the processed messages of one state."""
    state.processed.clear()


def _check_duplicates(msg, entries, _assertions_count, state) -> list:
    if len(entries) < _DUPLICATE_COUNT:
        return []
    if not _is_enabled(entries, "check_duplicates"):
        return []
    at = entries[1].at
    if msg in state.processed:
        return []
    state.processed.add(msg)
    return [f"Duplicate {at}", at]


def _check_scopes(msg, entries, _assertions_count, _state) -> list:
    at = entries[0].at
    if not _SCOPE_RE.match(msg):
        return [
            f"Scope should be defined before first colon: 'scope: subject', received: {msg!r}",
            at,
        ]
    return []


def _check_assertions_count(_msg, entries, assertions_count, _state) -> list:
    at = entries[0].at
    if not _is_enabled(entries, "check_assertions_count"):
        return []
    if assertions_count > 1:
        return ["Only one assertion per test allowed, looks like you have more", at]
    if assertions_count == 0:
        return ["Only one assertion per test allowed, looks like you have none", at]
    return []


def _is_enabled(entries, name) -> bool:
    return all(e.validations.get(name, True) for e in entries)


_VALIDATORS = {
    "check_duplicates": _check_duplicates,
    "check_scopes": _check_scopes,
    "check_assertions_count": _check_assertions_count,
}
