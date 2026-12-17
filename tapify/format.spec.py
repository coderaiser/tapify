from tapify import test
from tapify.format import add_spaces, format_output


@test("format: add_spaces prepends six spaces")
def _(t):
    result = add_spaces("ok")
    t.equal(result, "      ok")
    t.end()


@test("format: format_output indents every line")
def _(t):
    result = format_output("a\nb")
    t.equal(result, "      a\n      b")
    t.end()
