"""Before Mapara starts: is another copy already open? (1.0.0rc8)

Mapara always runs at the same address (port 8501). If another copy is
already running there, a new one cannot start, and the browser would show the
copy that is open, possibly an older version, without saying so.

Every running Mapara leaves a small record (note_running): its version, its
folder and its process number. The launchers (Mapara.command, Mapara.bat) run

    python -m mapara.launch

before starting, and start Mapara only if it exits with 0. Exit code 3 means
"do not start". Any other code (Python itself failing) lets the launcher go
on as before, so this check can never keep Mapara from starting."""
import json
import os
import signal
import socket
import sys
import time
import webbrowser
from pathlib import Path

from .meta import VERSION

PORT = 8501
HERE = Path(__file__).resolve().parents[1]           # the Mapara folder
DONT_START = 3

TEXTS = {
    "other": ("Another copy of Mapara is already open: version {version}, from the "
              "folder {folder}.\nPress Enter to close it and start this one "
              "(version {this}), or close this window to keep using the one that "
              "is open."),
    "same": "Mapara is already open. Showing it in your browser.",
    "unknown": ("Another program is using the address Mapara needs (port {port}). "
                "It may be an older copy of Mapara. Close it and start Mapara "
                "again. If you cannot find it, restart the computer."),
    "close_window": "Press Enter to close this window.",
}


def record_file(port=PORT):
    env = os.environ.get("MAPARA_RUNNING_FILE")
    if env:
        return Path(env)
    return Path.home() / ".mapara" / f"running-{port}.json"


_noted = False


def note_running(port=PORT):
    """Called by the app: remember which Mapara is running (once per process)."""
    global _noted
    if _noted:
        return
    _noted = True
    try:
        f = record_file(port)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"version": VERSION, "folder": str(HERE),
                                   "pid": os.getpid(), "port": port}),
                       encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass                       # only a convenience for the launcher


def port_in_use(port=PORT):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def pid_alive(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    if sys.platform.startswith("win"):
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259      # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def running(port=PORT):
    """The record of the Mapara open at this port, or None."""
    try:
        rec = json.loads(record_file(port).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(rec, dict) or rec.get("port") != port or not pid_alive(rec.get("pid")):
        return None
    return rec


def same_folder(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except (OSError, TypeError, ValueError):
        return False


def stop(pid, port=PORT, wait=15.0):
    """Close the other copy and wait until its address is free."""
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    end = time.time() + wait
    while time.time() < end:
        if not port_in_use(port):
            return True
        time.sleep(0.3)
    return not port_in_use(port)


def check(port=PORT, here=HERE, ask=input, say=print, show=webbrowser.open):
    """True when this Mapara should start."""
    if not port_in_use(port):
        return True
    rec = running(port)
    if rec is None:
        say(TEXTS["unknown"].format(port=port))
        _wait(ask)
        return False
    if same_folder(rec.get("folder"), here) and rec.get("version") == VERSION:
        say(TEXTS["same"])
        show(f"http://127.0.0.1:{port}")
        return False
    say(TEXTS["other"].format(version=rec.get("version", "?"),
                              folder=rec.get("folder", "?"), this=VERSION))
    try:
        ask("")
    except (EOFError, KeyboardInterrupt):
        return False
    if stop(rec["pid"], port):
        return True
    say(TEXTS["unknown"].format(port=port))
    _wait(ask)
    return False


def _wait(ask):
    try:
        ask(TEXTS["close_window"])
    except (EOFError, KeyboardInterrupt):
        pass


if __name__ == "__main__":
    sys.exit(0 if check() else DONT_START)
