import re

_ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def _clean(text: str, trim) -> str:
    lines = (trim(line) for line in _ANSI.sub('', text).split('\n'))
    return '\n'.join(line for line in lines if line)


def _strip(trim):
    def factory(operators):
        def operator(result: str, expected: str, message: str = 'should equal'):
            return operators['equal'](_clean(result, trim), expected, message)

        return operator

    return factory


strip_equal = _strip(str.strip)
strip_end_equal = _strip(str.rstrip)
