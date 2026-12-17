import queue
import sys

from tapify import test
from tapify.worker.create_console_log import CONSOLE_LOG, override_stdout


@test('create_console_log: routes writes to queue')
def _(t):
    q = queue.Queue()
    restore = override_stdout(q)
    sys.stdout.write('hello')
    restore()
    event, data = q.get_nowait()
    expected = ('console:log', 'hello', True)
    t.deep_equal((event, data['message'], event == CONSOLE_LOG), expected)
    t.end()


@test('create_console_log: restore puts write back')
def _(t):
    q = queue.Queue()
    original = sys.stdout.write
    restore = override_stdout(q)
    restore()
    t.ok(sys.stdout.write == original)
    t.end()
