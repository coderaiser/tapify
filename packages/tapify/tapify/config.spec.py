import os
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from tapify import config, test

_PACKAGES = Path(__file__).parents[2]

# (name, accessor, environment variable, set text, set value, default value)
_CASES = (
    ("timeout", config.timeout, "TAPIFY_TIMEOUT", "10", 10, 3000),
    ("check_skipped", config.check_skipped, "TAPIFY_CHECK_SKIPPED", "1", True, False),
    ("load_loop_timeout", config.load_loop_timeout, "TAPIFY_LOAD_LOOP_TIMEOUT", "7", 7, 5),
    ("check_duplicates", config.check_duplicates, "TAPIFY_CHECK_DUPLICATES", "0", False, True),
    ("check_scopes", config.check_scopes, "TAPIFY_CHECK_SCOPES", "0", False, True),
    (
        "check_assertions_count",
        config.check_assertions_count,
        "TAPIFY_CHECK_ASSERTIONS_COUNT",
        "0",
        False,
        True,
    ),
    ("is_ci", config.is_ci, "CI", "1", True, False),
    ("progress_bar_min", config.progress_bar_min, "TAPIFY_PROGRESS_BAR_MIN", "5", 5, 100),
    ("progress_bar_force", config.progress_bar_force, "TAPIFY_PROGRESS_BAR", "1", "1", None),
    (
        "terminal_emulator",
        config.terminal_emulator,
        "TERMINAL_EMULATOR",
        "JetBrains",
        "JetBrains",
        "",
    ),
    (
        "progress_bar_color",
        config.progress_bar_color,
        "TAPIFY_PROGRESS_BAR_COLOR",
        "red",
        "red",
        "#f9d472",
    ),
    (
        "progress_bar_stack",
        config.progress_bar_stack,
        "TAPIFY_PROGRESS_BAR_STACK",
        "0",
        False,
        True,
    ),
)


@contextmanager
def _env(name, value):
    with mock.patch.dict(os.environ):
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
        yield


def _register_set_case(name, accessor, variable, text, expected):
    @test(f"config: {name} parses the value of {variable}")
    def _(t):
        with _env(variable, text):
            t.equal(accessor(), expected)
        t.end()


def _register_default_case(name, accessor, variable, default):
    @test(f"config: {name} returns the default when {variable} is absent")
    def _(t):
        with _env(variable, None):
            t.equal(accessor(), default)
        t.end()


for _name, _accessor, _variable, _text, _value, _default in _CASES:
    _register_set_case(_name, _accessor, _variable, _text, _value)
    _register_default_case(_name, _accessor, _variable, _default)


@test("config: timeout returns an int when the variable is set")
def _(t):
    with _env("TAPIFY_TIMEOUT", "10"):
        t.equal(type(config.timeout()), int)
    t.end()


@test("config: timeout returns an int when the variable is absent")
def _(t):
    with _env("TAPIFY_TIMEOUT", None):
        t.equal(type(config.timeout()), int)
    t.end()


@test("config: load_loop_timeout returns an int when the variable is absent")
def _(t):
    with _env("TAPIFY_LOAD_LOOP_TIMEOUT", None):
        t.equal(type(config.load_loop_timeout()), int)
    t.end()


@test("config: is_ci is false when CI is an empty text")
def _(t):
    with _env("CI", ""):
        t.equal(config.is_ci(), False)
    t.end()


def _direct_readers() -> list:
    found = []
    for path in sorted(_PACKAGES.rglob("*.py")):
        if path.name.endswith(".spec.py") or path.name == "config.py":
            continue
        text = path.read_text(encoding="utf-8")
        if "os.environ" in text or "os.getenv" in text:
            found.append(path.relative_to(_PACKAGES).as_posix())
    return found


@test("config: no module outside config.py reads the environment")
def _(t):
    t.deep_equal(_direct_readers(), [])
    t.end()
