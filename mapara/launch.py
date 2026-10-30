"""Before Mapara starts: is its address already in use? (1.0.0rc10)

Mapara always runs at the same address (port 8501). If another copy, or
another program, is already there, a new copy cannot start, and the browser
would show whatever is open there, possibly an older Mapara, without saying
so. The launchers (Mapara.command, Mapara.bat) run

    python -m mapara.launch

before starting, and start Mapara only if it exits with 0. Exit code 3 means
"do not start": the address is in use and the window explains what to do.
Any other code (Python itself failing) lets the launcher go on as before, so
this check can never keep Mapara from starting.

It only looks and explains. It never closes anything: rc8 and rc9 offered to
close the other copy, but no simple check can prove which program holds the
address, and closing the wrong one is worse than asking the person to close
it (1.0.0rc10)."""
import socket
import sys

PORT = 8501
DONT_START = 3

TEXTS = {
    "in_use": ("Mapara, or another program, is already using the address Mapara "
               "needs (port {port}).\nIf Mapara is already open, look for it in your "
               "browser at http://127.0.0.1:{port}. To start this copy instead, first "
               "close the other one: close its window, or restart the computer if "
               "you cannot find it."),
    "close_window": "Press Enter to close this window.",
}


def port_in_use(port=PORT):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def check(port=PORT, ask=input, say=print):
    """True when this Mapara can start. Never closes or opens anything."""
    if not port_in_use(port):
        return True
    say(TEXTS["in_use"].format(port=port))
    try:
        ask(TEXTS["close_window"])
    except (EOFError, KeyboardInterrupt):
        pass
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else DONT_START)
