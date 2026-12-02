"""Entry points called from Kotlin. `sink` is a Kotlin object with write(String)."""
import builtins
import contextlib
import sys
import traceback


class _Out(object):
    def __init__(self, sink):
        self.sink = sink

    def write(self, s):
        if s:
            self.sink.write(s)
        return len(s)

    def flush(self):
        pass


def _no_input(prompt=''):
    raise RuntimeError('Interactive input is not supported in the Android app')


def _run(sink, fn, *args, **kwargs):
    builtins.input = _no_input
    out = _Out(sink)
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            fn(*args, **kwargs)
            print('\nSelesai.')
        except BaseException:
            traceback.print_exc()


def info(sink):
    from pmca.commands.usb import infoCommand
    _run(sink, infoCommand, driverName='android')


def install(sink, apk_path):
    from pmca.commands.usb import installCommand
    _run(sink, installCommand, driverName='android', apkFile=apk_path)
