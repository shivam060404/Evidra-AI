import os
import time
from pathlib import Path

PULSE = Path(".data/pulse")
MAX_HEARTBEAT_AGE = 180


def worker_ready():
    try:
        return time.time() - PULSE.stat().st_mtime < MAX_HEARTBEAT_AGE
    except FileNotFoundError:
        return False


def heartbeat(stopped, progress):
    """Pulse while the process is responsive, including long provider calls."""
    while not stopped.is_set():
        if time.monotonic() > progress[0]:
            os._exit(70)
        PULSE.touch()
        stopped.wait(5)
