"""Run the hosted API and worker under a single container lifecycle."""

import os
import signal
import subprocess
import sys
import time
from threading import Event

from backend.worker.health import MAX_HEARTBEAT_AGE, PULSE, worker_ready


def supervise():
    api_env = os.environ.copy()
    required = ("DATABASE_URL", "WORKER_DATABASE_URL")
    missing = [name for name in required if not api_env.get(name, "").strip()]
    if missing:
        print(
            f"Missing required backend variables: {', '.join(missing)}", file=sys.stderr
        )
        return 1

    stopped = Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopped.set())

    PULSE.unlink(missing_ok=True)
    worker_url = api_env.pop("WORKER_DATABASE_URL")
    api_env["REQUIRE_WORKER_READY"] = "true"
    worker_env = {**api_env, "DATABASE_URL": worker_url}
    port = api_env.get("PORT", "8000")
    commands = {
        "worker": (["-m", "backend.worker.worker"], worker_env),
        "api": (
            [
                "-m",
                "uvicorn",
                "backend.api.app.main:app",
                "--host",
                "0.0.0.0",
                "--port",
                port,
                "--timeout-graceful-shutdown",
                "20",
                "--no-access-log",
            ],
            api_env,
        ),
    }
    processes = {}
    failed = False
    try:
        for name, (command, env) in commands.items():
            if stopped.is_set():
                break
            processes[name] = subprocess.Popen(
                [sys.executable, *command], env=env, start_new_session=True
            )
            print(f"{name} started (pid={processes[name].pid})", flush=True)

        started = time.monotonic()
        while not stopped.wait(1):
            for name, child in processes.items():
                if child.poll() is not None:
                    print(f"{name} exited ({child.returncode})", flush=True)
                    failed = True
            if time.monotonic() - started > MAX_HEARTBEAT_AGE and not worker_ready():
                print("Worker heartbeat expired", flush=True)
                failed = True
            if failed:
                break
    finally:
        for child in processes.values():
            if child.poll() is None:
                child.terminate()
        deadline = time.monotonic() + 25
        for child in processes.values():
            try:
                child.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    return int(failed)


if __name__ == "__main__":
    sys.exit(supervise())
