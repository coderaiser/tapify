def add_spaces(s: str) -> str:
    return f'      {s}'


def format_output(s: str) -> str:
    return '\n'.join(add_spaces(line) for line in s.splitlines())
