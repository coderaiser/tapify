from tapify import exit_codes, test


@test('exit_codes: OK is 0')
def _(t):
    result = exit_codes.OK
    t.equal(result, 0)
    t.end()


@test('exit_codes: FAIL is 1')
def _(t):
    result = exit_codes.FAIL
    t.equal(result, 1)
    t.end()


@test('exit_codes: WAS_STOP is 2')
def _(t):
    result = exit_codes.WAS_STOP
    t.equal(result, 2)
    t.end()


@test('exit_codes: UNHANDLED is 3')
def _(t):
    result = exit_codes.UNHANDLED
    t.equal(result, 3)
    t.end()


@test('exit_codes: INVALID_OPTION is 4')
def _(t):
    result = exit_codes.INVALID_OPTION
    t.equal(result, 4)
    t.end()


@test('exit_codes: SKIPPED is 5')
def _(t):
    result = exit_codes.SKIPPED
    t.equal(result, 5)
    t.end()
