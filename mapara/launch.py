"""Before Mapara starts: is its address already in use? (1.0.0rc10)

Mapara always runs at the same address (port 8501). If another copy, or
another program, is already there, a new copy cannot start, and the browser
would show whatever is open there, possibly an older Mapara, without saying
so. The launchers (Mapara.command, Mapara.bat) run

    python -m mapara.launch

before starting. Exit code 3 prevents startup: the address is in use and the
window explains what to do. Any other exit code (0, or Python itself
failing) lets the launcher continue as before, so this check can never keep
Mapara from starting when its address is free.

It never closes anything: rc8 and rc9 offered to close the other copy, but
no simple check can prove which program holds the address, and closing the
wrong one is worse than asking the person to close it (1.0.0rc10).

It opens nothing on its own either. Since 1.0.0rc11 it offers to show in the
browser what is open at the address (often Mapara itself, left running after
its tab was closed), and does so only when the person presses Enter. With no
answer at all (end of input) or Ctrl+C, nothing is opened."""
import socket
import sys
import webbrowser

PORT = 8501
DONT_START = 3

TEXTS = {           # approved by Cris for 1.0.0rc11
    "in_use": ("Mapara, or another program, is already using the address Mapara "
               "needs (port {port}).\nPress Enter to show it in your browser. If it "
               "is not Mapara, or it is an older version, close it first (close the "
               "window that says Starting Mapara, or restart the computer if you "
               "cannot find it) and start Mapara again."),
}


def port_in_use(port=PORT):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def address(port=PORT):
    return f"http://127.0.0.1:{port}"


def check(port=PORT, ask=input, say=print, show=webbrowser.open):
    """True when this Mapara can start. When the address is in use, explains,
    and shows the address in the browser only if Enter is pressed. Never
    closes anything."""
    if not port_in_use(port):
        return True
    say(TEXTS["in_use"].format(port=port))
    try:
        ask("")
    except (EOFError, KeyboardInterrupt):
        return False                  # no answer: nothing is opened
    try:
        show(address(port))
    except Exception:  # noqa: BLE001 - no browser found: the text already explains
        pass
    return False


if __name__ == "__main__":
    sys.exit(0 if check() else DONT_START)
