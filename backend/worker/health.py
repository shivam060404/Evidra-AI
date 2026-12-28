import time
from pathlib import Path

PULSE = Path(".data/pulse")
MAX_HEARTBEAT_AGE = 180


def worker_ready():
    try:
        return time.time() - PULSE.stat().st_mtime < MAX_HEARTBEAT_AGE
    except FileNotFoundError:
        return False
