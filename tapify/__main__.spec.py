import contextlib
import io
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from unittest import mock

from tapify import __main__ as main_module
from tapify import exit_codes, supertape, test, worker
from tapify.cli.parse_args import parse_args
from tapify.validator import reset_validations

_PY = sys.executable


def _run(args, env=None) -> int:
    e = {**os.environ, **(env or {})}
    return subprocess.run(
        [_PY, "-m", "tapify", *args], env=e, capture_output=True, check=False
    ).returncode


def _write_spec(body) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".spec.py", delete=False) as f:
        f.write(body)
        return f.name


def _cleanup(name):
    pathlib.Path(name).unlink()


@test("cli: no test files exits OK")
def _(t):
    t.equal(_run(["__nonexistent_glob__"]), 0)
    t.end()


@test("cli: all passing tests exits OK")
def _(t):
    name = _write_spec(
        'from tapify import test\n@test("scope: pass")\ndef _(t): t.ok(True); t.end()\n'
    )
    code = _run([name, "-f", "tap", "--no-worker"])
    _cleanup(name)
    t.equal(code, 0)
    t.end()


@test("cli: failing test exits FAIL (1)")
def _(t):
    name = _write_spec(
        'from tapify import test\n@test("scope: fail")\ndef _(t): t.ok(False); t.end()\n'
    )
    code = _run([name, "-f", "tap", "--no-worker"])
    _cleanup(name)
    t.equal(code, 1)
    t.end()


@test("cli: TAPIFY_CHECK_SKIPPED=1 with skipped exits SKIPPED (5)")
def _(t):
    name = _write_spec(
        'from tapify import test\n@test.skip("scope: skip")\ndef _(t): t.ok(True); t.end()\n'
    )
    code = _run([name, "-f", "tap", "--no-worker"], env={"TAPIFY_CHECK_SKIPPED": "1"})
    _cleanup(name)
    t.equal(code, 5)
    t.end()


@test("cli: TAPIFY_CHECK_SKIPPED=1 with skipped AND failed exits FAIL (1)")
def _(t):
    name = _write_spec(
        "from tapify import test\n"
        '@test.skip("scope: skip")\ndef _(t): t.ok(True); t.end()\n'
        '@test("scope: fail")\ndef _(t): t.ok(False); t.end()\n'
    )
    code = _run([name, "-f", "tap", "--no-worker"], env={"TAPIFY_CHECK_SKIPPED": "1"})
    _cleanup(name)
    t.equal(code, 1)  # fail beats skipped
    t.end()


@test("cli: unknown --format exits INVALID_OPTION (4)")
def _(t):
    code = _run(["-f", "nonexistent"])
    t.equal(code, 4)
    t.end()


@test("cli: worker mode passes too")
def _(t):
    name = _write_spec(
        'from tapify import test\n@test("scope: pass")\ndef _(t): t.ok(True); t.end()\n'
    )
    code = _run([name, "-f", "fail"])
    _cleanup(name)
    t.equal(code, 0)
    t.end()


@test("cli: dry run imports without running")
def _(t):
    name = _write_spec(
        "from tapify import test\n"
        '@test("scope: fail")\ndef _(t): raise RuntimeError("should not run")\n'
    )
    code = _run([name, "-f", "tap", "--no-worker", "--dry-run"])
    _cleanup(name)
    t.equal(code, 0)
    t.end()


@test("cli: bad --require module exits UNHANDLED (3)")
def _(t):
    code = _run(["-r", "__definitely_not_a_module__"])
    t.equal(code, 3)
    t.end()


@test("cli: __main__.py inside glob does not recurse")
def _(t):
    d = tempfile.mkdtemp()
    # "__main__.py" sorts before "z.spec.py": the nested run re-imports
    # __main__.py before finishing → infinite recursion without the fix
    pathlib.Path(d, "__main__.py").write_text("x = 1\n")
    pathlib.Path(d, "z.spec.py").write_text(
        'from tapify import test\n@test("scope: pass")\ndef _(t): t.ok(True); t.end()\n'
    )
    try:
        r = subprocess.run(
            [_PY, "-m", "tapify", "**/*.py", "-f", "tap", "--no-worker"],
            capture_output=True,
            cwd=d,
            timeout=30,
            check=False,
        )
        code = r.returncode
    finally:
        shutil.rmtree(d)
    t.equal(code, 0)
    t.end()


@test("cli: _import_file never loads a file as __main__")
def _(t):
    import tapify.__main__ as m

    d = tempfile.mkdtemp()
    p = pathlib.Path(d, "__main__.py")
    body = "import pathlib\n"
    body += 'pathlib.Path(__file__).with_name("name.txt").write_text(__name__)\n'
    p.write_text(body)
    try:
        m._import_file(p)
        loaded_as = (p.parent / "name.txt").read_text()
    finally:
        shutil.rmtree(d)
    t.not_equal(loaded_as, "__main__")
    t.end()


@test("cli: _import_file raises when Python cannot build a module spec")
def _(t):
    import importlib.util

    import tapify.__main__ as m
    from tapify.errors import NoModuleSpecError

    original = importlib.util.spec_from_file_location
    setattr(importlib.util, "spec_from_file_location", lambda *a, **kw: None)  # noqa: B010
    try:
        raised = False
        try:
            m._import_file(pathlib.Path("unused.py"))
        except NoModuleSpecError:
            raised = True
    finally:
        setattr(importlib.util, "spec_from_file_location", original)  # noqa: B010
    t.ok(raised)
    t.end()


@test("cli: --help exits OK and prints usage")
def _(t):
    import io

    import tapify.__main__ as m

    orig_argv = sys.argv
    orig_stdout = sys.stdout
    sys.argv = ["tapify", "--help"]
    sys.stdout = io.StringIO()
    code = None
    try:
        m.main()
    except SystemExit as e:
        code = e.code
    out = sys.stdout.getvalue()
    sys.stdout = orig_stdout
    sys.argv = orig_argv
    t.ok("Usage: python -m tapify" in out and code == 0)
    t.end()


@test("cli: --version prints version and exits OK")
def _(t):
    import io
    import re

    import tapify.__main__ as m

    orig_argv = sys.argv
    orig_stdout = sys.stdout
    sys.argv = ["tapify", "--version"]
    sys.stdout = io.StringIO()
    code = None
    try:
        m.main()
    except SystemExit as e:
        code = e.code
    out = sys.stdout.getvalue()
    sys.stdout = orig_stdout
    sys.argv = orig_argv
    t.ok(bool(re.match(r"^v\d+\.\d+", out)) and code == 0)
    t.end()


@test("cli: sync timeout does not block process exit")
def _(t):
    body = (
        "from tapify import test\n"
        "\n"
        "@test('scope: slow sync')\n"
        "def _(t):\n"
        "    import time\n"
        "    time.sleep(3)\n"
        "    t.ok(True)\n"
        "    t.end()\n"
    )
    d = tempfile.mkdtemp()
    spec = pathlib.Path(d, "slow.spec.py")
    spec.write_text(body)
    env = {**os.environ, "TAPIFY_TIMEOUT": "100"}
    start = time.monotonic()
    try:
        subprocess.run(
            [_PY, "-m", "tapify", "slow.spec.py", "-f", "tap", "--no-worker"],
            check=False,
            env=env,
            capture_output=True,
            cwd=d,
            timeout=30,
        )
    finally:
        shutil.rmtree(d)
    elapsed = time.monotonic() - start
    t.ok(elapsed < 2, f"process took {elapsed:.2f}s")
    t.end()


@contextlib.contextmanager
def _isolated_state():
    """Keep the tests and the options of the default state out of the running suite."""
    state = supertape._default_state
    saved_tests, saved_options = state.tests, state.options.copy()
    state.tests = []
    try:
        yield state
    finally:
        state.tests = saved_tests
        state.options = saved_options
        reset_validations()


@contextlib.contextmanager
def _working_directory(directory):
    previous = pathlib.Path.cwd()
    os.chdir(directory)
    try:
        yield
    finally:
        os.chdir(previous)


@test("cli: _collect_files returns nothing for an unmatched pattern")
def _(t):
    t.equal(main_module._collect_files(["__nonexistent_glob__"]), [])
    t.end()


@test("cli: _collect_files returns an absolute file once")
def _(t):
    name = _write_spec("")
    files = main_module._collect_files([name, name])
    _cleanup(name)
    t.equal(files, [pathlib.Path(name)])
    t.end()


@test("cli: _collect_files ignores an absolute path that is not a file")
def _(t):
    t.equal(main_module._collect_files(["/definitely/__missing__.spec.py"]), [])
    t.end()


@test("cli: _collect_files finds files by glob in sorted order")
def _(t):
    directory = pathlib.Path(tempfile.mkdtemp())
    (directory / "b.spec.py").write_text("")
    (directory / "a.spec.py").write_text("")
    with _working_directory(directory):
        files = main_module._collect_files(["*.spec.py", "./*.spec.py"])
    shutil.rmtree(directory)
    t.equal([file.name for file in files], ["a.spec.py", "b.spec.py"])
    t.end()


@test("cli: _collect_files skips the node_modules directory")
def _(t):
    directory = pathlib.Path(tempfile.mkdtemp())
    (directory / "node_modules").mkdir()
    (directory / "node_modules" / "a.spec.py").write_text("")
    with _working_directory(directory):
        files = main_module._collect_files(["**/*.spec.py"])
    shutil.rmtree(directory)
    t.equal(files, [])
    t.end()


@test("cli: _configure sets the format option of supertape")
def _(t):
    with _isolated_state() as state:
        main_module._configure(parse_args(["-f", "short"]))
        t.equal(state.options["format"], "short")
    t.end()


def _configure_bad_require():
    """Run `_configure` with a missing module. Return the exit code and the stderr text."""
    code = None
    with _isolated_state(), contextlib.redirect_stderr(io.StringIO()) as err:
        try:
            main_module._configure(parse_args(["-r", "__not_a_module__"]))
        except SystemExit as error:
            code = error.code

    return code, err.getvalue()


@test("cli: _configure exits with UNHANDLED when a required module fails")
def _(t):
    t.equal(_configure_bad_require()[0], exit_codes.UNHANDLED)
    t.end()


@test("cli: _configure writes the traceback of a required module that fails")
def _(t):
    t.match(_configure_bad_require()[1], "ModuleNotFoundError")
    t.end()


@test("cli: _load_modules registers the test cases of the files")
def _(t):
    name = _write_spec(
        'from tapify import test\n@test("scope: loaded")\ndef _(t): t.ok(True); t.end()\n'
    )
    with _isolated_state() as state:
        main_module._load_modules([pathlib.Path(name)])
        messages = [case.message for case in state.tests]
    _cleanup(name)
    t.equal(messages, ["scope: loaded"])
    t.end()


@test("cli: _run returns the exit code of a run without worker")
def _(t):
    with _isolated_state(), contextlib.redirect_stdout(io.StringIO()):
        code = main_module._run(parse_args(["--no-worker", "-f", "tap"]))
    t.equal(code, exit_codes.OK)
    t.end()


@test("cli: _run returns UNHANDLED when the run raises")
def _(t):
    with (
        _isolated_state(),
        contextlib.redirect_stderr(io.StringIO()),
        mock.patch.object(worker, "run_with_worker", side_effect=RuntimeError("boom")),
    ):
        code = main_module._run(parse_args(["-f", "tap"]))
    t.equal(code, exit_codes.UNHANDLED)
    t.end()


@test("cli: --help lists the flags that turn the checks off")
def _(t):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main_module._print_help()
    flags = ("--no-check-duplicates", "--no-check-scopes", "--no-check-assertions-count")
    t.deep_equal([flag in out.getvalue() for flag in flags], [True, True, True])
    t.end()
