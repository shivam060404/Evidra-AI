"""Run the hosted API and worker under a single container lifecycle."""

import os
import signal
import subprocess
import sys
import time
from threading import Event

from dotenv import dotenv_values
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

from backend.worker.health import MAX_HEARTBEAT_AGE, PULSE, worker_ready


def check_database(name, value, role, table):
    try:
        url = make_url(value)
    except (ArgumentError, ValueError):
        return f"{name} is not a valid database URL"
    if url.drivername != "postgresql+psycopg" or url.username != role or not url.host:
        return f"{name} must use postgresql+psycopg and the {role} role"

    engine = create_engine(
        url, connect_args={"connect_timeout": 5}, hide_parameters=True
    )
    try:
        with engine.connect() as conn:
            if not conn.scalar(text("SELECT row_security_active('public.cases')")):
                return f"{name} must use a restricted role with case isolation enabled"
            conn.execute(text(f"SELECT 1 FROM public.{table} WHERE false"))
    except SQLAlchemyError as exc:
        code = getattr(getattr(exc, "orig", None), "sqlstate", None)
        if code in {"42P01", "42704"}:
            return f"{name} reached PostgreSQL but the Evidra schema is missing. Run alembic upgrade head."
        if code == "42501":
            return f"{name} reached PostgreSQL but the {role} grants are incomplete"
        return f"{name} could not verify PostgreSQL access. Check the private hostname and {role} credentials."
    finally:
        engine.dispose()
    return None


def runtime_environment():
    env = os.environ.copy()
    # Never mix a deployed database with a worker URL from another environment.
    if "DATABASE_URL" not in env and "WORKER_DATABASE_URL" not in env:
        local = dotenv_values(".env")
        for name in ("DATABASE_URL", "WORKER_DATABASE_URL"):
            if local.get(name):
                env[name] = local[name]
    return env


def supervise():
    api_env = runtime_environment()
    required = ("DATABASE_URL", "WORKER_DATABASE_URL")
    missing = [name for name in required if not api_env.get(name, "").strip()]
    if missing:
        print(
            f"Missing required backend variables: {', '.join(missing)}", file=sys.stderr
        )
        return 1

    for name, role, table in (
        ("DATABASE_URL", "appuser", "demo_revocations"),
        ("WORKER_DATABASE_URL", "workeruser", "accepted_steps"),
    ):
        if problem := check_database(name, api_env[name], role, table):
            print(problem, file=sys.stderr)
            return 1

    api_url = make_url(api_env["DATABASE_URL"])
    worker_url = make_url(api_env["WORKER_DATABASE_URL"])
    if (api_url.host, api_url.port or 5432, api_url.database) != (
        worker_url.host,
        worker_url.port or 5432,
        worker_url.database,
    ):
        print(
            "The API and worker must use the same PostgreSQL database", file=sys.stderr
        )
        return 1

    stopped = Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopped.set())

    PULSE.unlink(missing_ok=True)
    for key in ("POSTGRES_PASSWORD", "APP_PASSWORD", "WORKER_PASSWORD"):
        api_env.pop(key, None)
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
