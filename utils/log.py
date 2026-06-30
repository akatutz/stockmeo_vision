import sys


def configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def log(message):
    configure_stdio()
    try:
        if sys.stdout is not None:
            print(message)
    except Exception:
        pass
