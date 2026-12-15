from tapify import test
from tapify.format import add_spaces, format_output


@test("format: add_spaces prepends six spaces")
def _(t):
    t.equal(add_spaces("ok"), "      ok")
    t.end()


@test("format: format_output indents every line")
def _(t):
    t.equal(format_output("a\nb"), "      a\n      b")
    t.end()
