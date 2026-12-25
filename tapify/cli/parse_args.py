import argparse
import sys

from tapify import config, exit_codes
from tapify.formatter import find_entry_points

VALID_FORMATS = ('tap', 'fail', 'short', 'progress-bar', 'time', 'json-lines', 'json-lines-fail')


_OPTIONS = (
    'version',
    'help',
    'check-duplicates',
    'check-scopes',
    'check-assertions-count',
    'worker',
    'dry-run',
    'format',
    'require',
)


def _distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (x != y))
    return row[-1]


def _invalid_option(option: str) -> str:
    name = option.partition('=')[0]
    if not name.startswith('--'):
        return f"Invalid option '{name[:2]}'"
    name = name.removeprefix('--').removeprefix('no-')
    if len(name) == 1:
        return f"Invalid option '-{name}'"
    closest = min(_OPTIONS, key=lambda known: _distance(name, known))
    return f'Invalid option `--{name}`. Perhaps you meant `--{closest}`'


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(exit_codes.INVALID_OPTION, f'{self.prog}: error: {message}\n')


def _default_format() -> str:
    return 'fail' if config.is_ci() else 'progress-bar'


def _add_check(parser: argparse.ArgumentParser, short: str, name: str, default: bool) -> None:
    """Add `-x/--name` to turn a check on and `--no-name` to turn it off."""
    parser.add_argument(
        short,
        f'--{name}',
        action=argparse.BooleanOptionalAction,
        default=default,
    )


def parse_args(argv=None):
    p = _Parser(prog='tapify', add_help=False, allow_abbrev=False)
    p.add_argument('-h', '--help', action='store_true')
    p.add_argument('-v', '--version', action='store_true')
    p.add_argument('-f', '--format', default=_default_format())
    p.add_argument('-r', '--require', action='append', default=[], metavar='MODULE')
    _add_check(p, '-d', 'check-duplicates', config.check_duplicates())
    _add_check(p, '-s', 'check-scopes', config.check_scopes())
    _add_check(p, '-a', 'check-assertions-count', config.check_assertions_count())
    p.add_argument('--worker', action=argparse.BooleanOptionalAction, default=True)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('patterns', nargs='*')
    args, unknown = p.parse_known_intermixed_args(argv if argv is not None else sys.argv[1:])

    if unknown:
        sys.stderr.write(f'{_invalid_option(unknown[0])}\n')
        sys.exit(exit_codes.INVALID_OPTION)

    if args.format not in VALID_FORMATS and not find_entry_points(args.format):
        sys.stderr.write(f'tapify: unknown format {args.format!r}\n')
        sys.exit(exit_codes.FAIL)

    return args
