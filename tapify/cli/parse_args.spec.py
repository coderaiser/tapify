import io
import os
import sys

from tapify import test
from tapify.cli.parse_args import parse_args


@test('parse_args: default format is progress-bar outside CI')
def _(t):
    os.environ.pop('CI', None)
    result = parse_args([]).format
    expected = 'progress-bar'
    t.equal(result, expected)
    t.end()


@test('parse_args: default format is fail inside CI')
def _(t):
    os.environ['CI'] = '1'
    result = parse_args([]).format
    os.environ.pop('CI')
    expected = 'fail'
    t.equal(result, expected)
    t.end()


@test('parse_args: -f overrides default')
def _(t):
    result = parse_args(['-f', 'fail']).format
    expected = 'fail'
    t.equal(result, expected)
    t.end()


@test('parse_args: --no-worker sets worker to False')
def _(t):
    t.not_ok(parse_args(['--no-worker']).worker)
    t.end()


@test('parse_args: --dry-run flag')
def _(t):
    t.ok(parse_args(['--dry-run']).dry_run)
    t.end()


@test('parse_args: validation defaults from env')
def _(t):
    saved = os.environ.get('TAPIFY_CHECK_SCOPES')
    os.environ['TAPIFY_CHECK_SCOPES'] = '0'
    args = parse_args(['-s'])
    if saved is None:
        os.environ.pop('TAPIFY_CHECK_SCOPES', None)
    else:
        os.environ['TAPIFY_CHECK_SCOPES'] = saved
    t.ok(args.check_scopes)
    t.end()


@test('parse_args: the checks are on without flags')
def _(t):
    args = parse_args([])
    expected = (True, True, True)
    t.deep_equal(
        (args.check_duplicates, args.check_scopes, args.check_assertions_count),
        expected,
    )
    t.end()


@test('parse_args: --no-check-duplicates turns the check off')
def _(t):
    t.not_ok(parse_args(['--no-check-duplicates']).check_duplicates)
    t.end()


@test('parse_args: --no-check-scopes turns the check off')
def _(t):
    t.not_ok(parse_args(['--no-check-scopes']).check_scopes)
    t.end()


@test('parse_args: --no-check-assertions-count turns the check off')
def _(t):
    t.not_ok(parse_args(['--no-check-assertions-count']).check_assertions_count)
    t.end()


@test('parse_args: --no-check-scopes does not turn off the other checks')
def _(t):
    args = parse_args(['--no-check-scopes'])
    expected = (True, True)
    t.deep_equal((args.check_duplicates, args.check_assertions_count), expected)
    t.end()


@test('parse_args: the last flag wins')
def _(t):
    t.ok(parse_args(['--no-check-scopes', '-s']).check_scopes)
    t.end()


@test('parse_args: --worker after --no-worker turns the worker on')
def _(t):
    t.ok(parse_args(['--no-worker', '--worker']).worker)
    t.end()


@test('parse_args: require collects modules')
def _(t):
    args = parse_args(['-r', 'json', '-r', 'os'])
    expected = ['json', 'os']
    result = args.require
    t.deep_equal(result, expected)
    t.end()


@test('parse_args: unknown format exits FAIL')
def _(t):
    import io
    import sys

    raised = False
    orig_stderr = sys.stderr
    sys.stderr = io.StringIO()
    try:
        parse_args(['-f', '__nope__'])
    except SystemExit as e:
        raised = e.code == 1
    finally:
        sys.stderr = orig_stderr
    t.ok(raised)
    t.end()


@test('parse_args: help flag')
def _(t):
    args = parse_args(['-h'])
    t.ok(args.help)
    t.end()


@test('parse_args: version flag')
def _(t):
    args = parse_args(['--version'])
    t.ok(args.version)
    t.end()


@test('parse_args: unknown option exits INVALID_OPTION')
def _(t):
    code = None
    stderr = sys.stderr
    sys.stderr = io.StringIO()
    try:
        parse_args(['--nope'])
    except SystemExit as e:
        code = e.code
    finally:
        sys.stderr = stderr
    t.equal(code, 4)
    t.end()


def _stderr_of(argv):
    stderr = sys.stderr
    sys.stderr = io.StringIO()
    try:
        parse_args(argv)
    except SystemExit:
        return sys.stderr.getvalue()
    finally:
        sys.stderr = stderr


@test('parse_args: unknown option: suggests the closest one')
def _(t):
    result = _stderr_of(['--format'])
    expected = 'Invalid option `--format`. Perhaps you meant `--format`\n'
    t.equal(result, expected)
    t.end()


@test('parse_args: unknown short option')
def _(t):
    result = _stderr_of(['-xz'])
    expected = "Invalid option '-x'\n"
    t.equal(result, expected)
    t.end()


@test('parse_args: unknown negated option of one letter')
def _(t):
    result = _stderr_of(['--no-x'])
    expected = "Invalid option '-x'\n"
    t.equal(result, expected)
    t.end()


@test('parse_args: files around options')
def _(t):
    result = parse_args(['a', '--dry-run', 'b']).patterns
    expected = ['a', 'b']
    t.deep_equal(result, expected)
    t.end()


@test('parse_args: an option without a value')
def _(t):
    result = _stderr_of(['-f'])
    t.match(result, 'expected one argument')
    t.end()
