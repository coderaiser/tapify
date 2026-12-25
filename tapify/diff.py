import difflib
import sys

from tapify.format import add_spaces, format_output
from tapify.pretty import pretty

EXPECTED = '-'
RESULT = '+'
FILE_HEADERS = ('---', '+++')
CHUNK_HEADER = '@@'
FILE_HEADERS_COUNT = len(FILE_HEADERS)

GREEN = '\x1b[32m'
RED = '\x1b[31m'
RESET = '\x1b[39m'


def diff(expected, result) -> str:
    """diff(expected, result) — argument order matches supertape."""
    expected_lines = pretty(expected).splitlines()
    result_lines = pretty(result).splitlines()
    lines = list(difflib.unified_diff(expected_lines, result_lines, lineterm=''))

    if not lines:
        return ''

    body_lines = lines[FILE_HEADERS_COUNT:]
    body_lines = [line for line in body_lines if not line.startswith(CHUNK_HEADER)]

    if not body_lines:
        return ''

    padded_lines = [_pad_marker(line) for line in body_lines]
    colored_lines = [_colorize(line) for line in padded_lines]

    return add_spaces('diff: |-') + '\n' + format_output('\n'.join(colored_lines))


def _pad_marker(line: str) -> str:
    is_marked = line.startswith((EXPECTED, RESULT))
    is_file_header = line.startswith(FILE_HEADERS)

    if is_marked and not is_file_header:
        return f'{line[0]} {line[1:]}'

    if line.startswith(' '):
        return f' {line}'

    return line


def _colorize(line: str) -> str:
    if not sys.stdout.isatty():
        return line

    marker = line[:1]

    if marker == EXPECTED:
        return f'{GREEN}{line}{RESET}'

    if marker == RESULT:
        return f'{RED}{line}{RESET}'

    return line
