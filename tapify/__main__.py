import errno
import importlib
import importlib.util
import os
import sys
import traceback
from contextlib import suppress
from functools import partial
from pathlib import Path

from tapify import __version__, errors, exit_codes, supertape, worker
from tapify.cli.parse_args import VALID_FORMATS, parse_args
from tapify.stop import stop_on_interrupt
from tapify.supertape import init
from tapify.validator import set_validations

_LOAD_ERRORS = (Exception,)


def main():
    _enable_windows_ansi()
    args = parse_args(sys.argv[1:])

    if args.help:
        _print_help()
        sys.exit(exit_codes.OK)

    if args.version:
        sys.stdout.write(f'v{__version__}\n')
        sys.exit(exit_codes.OK)

    files = _collect_files(args.patterns)
    args.worker = args.worker and bool(files) and not args.dry_run and not worker.is_traced()

    if not args.worker:
        _configure(args)

    if not files:
        sys.exit(exit_codes.OK)

    if not args.worker and not args.dry_run:
        try:
            _load_modules(files)
        except _LOAD_ERRORS:
            sys.stderr.write(traceback.format_exc())
            sys.exit(exit_codes.UNHANDLED)

    sys.exit(_run(args, files))


def _enable_windows_ansi():
    """Enable the ANSI escape codes of a Windows console."""
    if os.name == 'nt':
        with suppress(ImportError):
            import colorama  # noqa: PLC0415 - Import colorama on Windows only.

            colorama.just_fix_windows_console()


def _configure(args):
    """Apply the validations. Import the required modules. Initialize supertape."""
    set_validations(
        {
            'check_duplicates': args.check_duplicates,
            'check_scopes': args.check_scopes,
            'check_assertions_count': args.check_assertions_count,
        }
    )

    for module in args.require:
        try:
            importlib.import_module(module)
        except Exception:  # noqa: BLE001 - Report every error of a required module.
            sys.stderr.write(traceback.format_exc())
            sys.exit(exit_codes.UNHANDLED)

    init(
        {
            'run': False,
            'quiet': True,
            'format': args.format,
            'stream': sys.stdout,
            'check_duplicates': args.check_duplicates,
            'check_scopes': args.check_scopes,
            'check_assertions_count': args.check_assertions_count,
        }
    )


def _collect_files(patterns: list[str]) -> list[Path]:
    """Return the files of the patterns. Return each file one time.

    On Windows, the path "/x/y.py" has a root but no drive.
    Then is_absolute() is false, but glob() rejects the path.
    """
    files: list[Path] = []
    for pattern in patterns:
        for path in _expand(pattern):
            if path not in files:
                files.append(path)
    return files


def _expand(pattern: str) -> list[Path]:
    candidate = Path(pattern)
    if candidate.is_file() and (candidate.anchor or 'node_modules' not in candidate.parts):
        return [candidate]
    if candidate.is_dir():
        return [candidate]
    anchor = candidate.anchor
    root = Path(anchor)
    relative = str(candidate.relative_to(anchor)) if anchor else pattern
    return [
        path
        for path in sorted(root.glob(relative))
        if 'node_modules' not in path.relative_to(root).parts
    ]


def _load_modules(files: list[Path]):
    """Import each file. An import registers the test cases of the file."""
    for file in files:
        _import_file(file)


def load_tests(args, files):
    _configure(args)
    _load_modules(files)
    return supertape.get_tests(), _end


def _run(args, files=()) -> int:
    """Run the test cases. A worker imports the files in its own process."""
    try:
        with stop_on_interrupt() as is_stop:
            if args.worker:
                load = partial(importlib.import_module('tapify.__main__').load_tests, args, files)
                return worker.run_with_worker(load, format_name=args.format, is_stop=is_stop)
            code = worker.run_without_worker(
                supertape.get_tests(), format_name=args.format, is_stop=is_stop
            )
            return code if code != exit_codes.OK else _end()
    except KeyboardInterrupt:
        if sys.stderr.isatty():
            sys.stderr.write('\r\x1b[2K\x1b[?7h\x1b[?25h')
        return exit_codes.WAS_STOP
    except Exception as error:  # noqa: BLE001 - Report every error of the run.
        if _is_closed_pipe(error):
            _discard_stdout()
            return exit_codes.FAIL
        sys.stderr.write(traceback.format_exc())
        return exit_codes.UNHANDLED


def _is_closed_pipe(error: Exception) -> bool:
    """On Windows a write to a closed pipe raises OSError with EINVAL."""
    if isinstance(error, BrokenPipeError):
        return True
    return os.name == 'nt' and isinstance(error, OSError) and error.errno == errno.EINVAL


def _discard_stdout() -> None:
    with suppress(OSError, ValueError):
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        os.close(devnull)


def _end() -> int:
    """Run the hooks of the end. Return the first code that is not OK."""
    codes = [hook() for hook in supertape.get_when_tests_ends()]
    return next((code for code in codes if code), exit_codes.OK)


def _import_file(path: Path):
    """Import the file as a module.

    Do not use path.stem as the module name.
    The file "__main__.py" would get the name "__main__".
    Then the import runs main() again, and the recursion does not end.
    """
    name = f'tapify_spec_{path.stem}'
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise errors.NoModuleSpecError(path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)


def _print_help():
    sys.stdout.write(
        """\
Usage: python -m tapify [options] [glob ...]

Options:
  -h, --help                       display help
  -v, --version                    output version
  -f, --format FORMAT              {formats}
                                   default: progress-bar (fail on CI)
  -r, --require MODULE             import module before test files (repeatable)
  -d, --check-duplicates           check duplicate test names (default: on)
  -s, --check-scopes               enforce 'scope: subject' format (default: on)
  -a, --check-assertions-count     enforce one assertion per test (default: on)
      --no-check-duplicates        turn the duplicate names check off
      --no-check-scopes            turn the scope format check off
      --no-check-assertions-count  turn the assertions count check off
      --no-worker                  disable worker process
      --dry-run                    import files, do not run
""".replace('{formats}', ' | '.join(VALID_FORMATS))
    )


if __name__ == '__main__':
    main()
