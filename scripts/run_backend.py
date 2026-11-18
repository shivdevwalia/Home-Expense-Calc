"""Development reload adapter; contain Windows console signals to owned workers."""

import os
import signal
import subprocess
import sys
import threading

from watchfiles import PythonFilter, watch

args = [
    sys.executable,
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    "8000",
    "--no-access-log",
]

if sys.platform != "win32":
    os.execv(sys.executable, [*args, "--reload", "--reload-dir", "app"])

# Uvicorn's Windows reload sends console-wide CTRL_C_EVENT, which can terminate
# Next/npm or stall when isolated. Use its already-installed watchfiles dependency
# to restart only this owned worker. No application modules or dependencies change.
stopping = threading.Event()


def start():
    return subprocess.Popen(
        args, creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL
    )


child = start()


def stop(*_):
    stopping.set()
    stop_worker()


def stop_worker():
    if child.poll() is None:
        subprocess.run(
            ["taskkill", "/PID", str(child.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        child.wait(timeout=10)


signal.signal(signal.SIGTERM, stop)
try:
    print(
        "[reload] Watching backend/app with WatchFiles (Windows isolated worker).",
        flush=True,
    )
    for changes in watch(
        "app",
        watch_filter=PythonFilter(),
        stop_event=stopping,
        yield_on_timeout=True,
        rust_timeout=500,
    ):
        if child.poll() is not None:
            sys.exit(child.returncode)
        if changes and not stopping.is_set():
            print(
                "[reload] Python source changed; restarting backend worker.", flush=True
            )
            stop_worker()
            child = start()
except KeyboardInterrupt:
    stop()
    sys.exit(0)
finally:
    stop()
